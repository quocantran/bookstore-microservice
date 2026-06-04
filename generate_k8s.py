import os
import yaml

K8S_DIR = 'k8s'
os.makedirs(K8S_DIR, exist_ok=True)

services = [
    {'name': 'customer-service', 'port': 8000},
    {'name': 'staff-service', 'port': 8000},
    {'name': 'product-service', 'port': 8000},
    {'name': 'cart-service', 'port': 8000},
    {'name': 'order-service', 'port': 8000},
    {'name': 'pay-service', 'port': 8000},
    {'name': 'ship-service', 'port': 8000},
    {'name': 'comment-rate-service', 'port': 8000},
    {'name': 'recommender-service', 'port': 8000},
    {'name': 'api-gateway', 'port': 8000},
    {'name': 'frontend', 'port': 80}
]

databases = [
    {'name': 'mysql', 'port': 3306, 'pvc_size': '10Gi', 'mount_path': '/var/lib/mysql'},
    {'name': 'postgres', 'port': 5432, 'pvc_size': '10Gi', 'mount_path': '/var/lib/postgresql/data'},
    {'name': 'neo4j', 'port': 7687, 'pvc_size': '5Gi', 'mount_path': '/data', 'extra_ports': [{'name': 'http', 'port': 7474, 'targetPort': 7474}]}
]

def generate_db_manifest(db):
    name = db['name']
    
    # PVC
    pvc = {
        'apiVersion': 'v1',
        'kind': 'PersistentVolumeClaim',
        'metadata': {'name': f'{name}-pvc', 'labels': {'app': name}},
        'spec': {
            'accessModes': ['ReadWriteOnce'],
            'resources': {'requests': {'storage': db['pvc_size']}}
        }
    }
    
    # Service
    ports = [{'port': db['port'], 'targetPort': db['port']}]
    if 'extra_ports' in db:
        ports.extend(db['extra_ports'])
        
    svc = {
        'apiVersion': 'v1',
        'kind': 'Service',
        'metadata': {'name': name, 'labels': {'app': name}},
        'spec': {
            'ports': ports,
            'selector': {'app': name},
            'type': 'ClusterIP'
        }
    }
    
    # Deployment
    deploy = {
        'apiVersion': 'apps/v1',
        'kind': 'Deployment',
        'metadata': {'name': name, 'labels': {'app': name}},
        'spec': {
            'replicas': 1,
            'selector': {'matchLabels': {'app': name}},
            'template': {
                'metadata': {'labels': {'app': name}},
                'spec': {
                    'containers': [{
                        'name': name,
                        'image': f'{name}:latest', # Placeholder
                        'ports': [{'containerPort': p['port']} for p in ports],
                        'volumeMounts': [{'name': f'{name}-data', 'mountPath': db['mount_path']}]
                    }],
                    'volumes': [{
                        'name': f'{name}-data',
                        'persistentVolumeClaim': {'claimName': f'{name}-pvc'}
                    }]
                }
            }
        }
    }
    
    with open(os.path.join(K8S_DIR, f'{name}-db.yaml'), 'w') as f:
        yaml.dump_all([pvc, svc, deploy], f, default_flow_style=False, sort_keys=False)

def generate_service_manifest(svc):
    name = svc['name']
    
    # Service
    service = {
        'apiVersion': 'v1',
        'kind': 'Service',
        'metadata': {'name': name, 'labels': {'app': name}},
        'spec': {
            'ports': [{'port': svc['port'], 'targetPort': svc['port']}],
            'selector': {'app': name},
            'type': 'ClusterIP'
        }
    }
    if name == 'frontend':
        service['spec']['type'] = 'LoadBalancer'
    
    # Deployment
    deploy = {
        'apiVersion': 'apps/v1',
        'kind': 'Deployment',
        'metadata': {'name': name, 'labels': {'app': name}},
        'spec': {
            'replicas': 2 if name in ['frontend', 'api-gateway'] else 1,
            'selector': {'matchLabels': {'app': name}},
            'template': {
                'metadata': {'labels': {'app': name}},
                'spec': {
                    'containers': [{
                        'name': name,
                        'image': f'myregistry/{name}:latest',
                        'ports': [{'containerPort': svc['port']}],
                        'envFrom': [{'configMapRef': {'name': 'app-config'}}, {'secretRef': {'name': 'app-secrets'}}]
                    }]
                }
            }
        }
    }
    
    with open(os.path.join(K8S_DIR, f'{name}.yaml'), 'w') as f:
        yaml.dump_all([service, deploy], f, default_flow_style=False, sort_keys=False)

for db in databases:
    generate_db_manifest(db)

for svc in services:
    generate_service_manifest(svc)

# Generate ConfigMap and Secrets template
config = {
    'apiVersion': 'v1',
    'kind': 'ConfigMap',
    'metadata': {'name': 'app-config'},
    'data': {
        'DB_HOST': 'mysql',
        'PG_HOST': 'postgres',
        'NEO4J_URI': 'bolt://neo4j:7687'
    }
}
secret = {
    'apiVersion': 'v1',
    'kind': 'Secret',
    'metadata': {'name': 'app-secrets'},
    'type': 'Opaque',
    'stringData': {
        'DB_PASSWORD': 'password',
        'PG_PASSWORD': 'password',
        'NEO4J_PASSWORD': 'password'
    }
}
with open(os.path.join(K8S_DIR, 'config-and-secrets.yaml'), 'w') as f:
    yaml.dump_all([config, secret], f, default_flow_style=False, sort_keys=False)
