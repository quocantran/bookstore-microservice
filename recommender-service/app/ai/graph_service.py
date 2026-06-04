"""
Neo4j Knowledge Graph Service for Product Recommendations.

Graph Schema:
  Nodes:
    - User   {id, name}
    - Product {id, name, price, category}
    - Category {id, name}

  Edges:
    - (User)-[:VIEWED {weight, count}]->(Product)
    - (User)-[:PURCHASED {weight, count}]->(Product)
    - (User)-[:ADDED_TO_CART {weight, count}]->(Product)
    - (Product)-[:BELONGS_TO]->(Category)
    - (Product)-[:SIMILAR {score}]->(Product)

Weighted edge formula:
  w(u,p) = α·clicks + β·cart + γ·purchases
  where α=1, β=3, γ=5
"""
import os
import logging
from neo4j import GraphDatabase

logger = logging.getLogger(__name__)

NEO4J_URI = os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
NEO4J_USER = os.environ.get('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.environ.get('NEO4J_PASSWORD', 'bookstore2024')

# Behavior weights
ALPHA = 1   # view/click
BETA = 3    # add_to_cart
GAMMA = 5   # purchase


class Neo4jService:
    """
    Knowledge Graph service using Neo4j.
    Manages graph construction and traversal-based recommendations.
    """

    def __init__(self):
        self._driver = None
        self._connected = False

    def _connect(self):
        """Lazy connection to Neo4j."""
        if self._connected:
            return self._driver is not None
        self._connected = True
        try:
            self._driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
            self._driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {NEO4J_URI}")
            return True
        except Exception as e:
            logger.warning(f"Cannot connect to Neo4j: {e}")
            self._driver = None
            return False

    def close(self):
        if self._driver:
            self._driver.close()

    # ── Graph Construction ──────────────────────────────────────────────

    def build_graph(self, products, categories, behaviors):
        """
        Build the entire knowledge graph from scratch.

        Args:
            products: list of dicts {id, name, price, category, category_id}
            categories: list of dicts {id, name}
            behaviors: list of dicts {user_id, product_id, action}
        Returns: summary dict
        """
        if not self._connect():
            return {'error': 'Cannot connect to Neo4j'}

        with self._driver.session() as session:
            # Clear existing graph
            session.run("MATCH (n) DETACH DELETE n")
            logger.info("Cleared existing graph data")

            # Create constraints for performance
            try:
                session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE")
                session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE")
                session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Category) REQUIRE c.id IS UNIQUE")
            except Exception as e:
                logger.warning(f"Constraint creation issue (may already exist): {e}")

            # Create Category nodes
            for cat in categories:
                session.run(
                    "CREATE (c:Category {id: $id, name: $name})",
                    id=cat['id'], name=cat['name']
                )
            logger.info(f"Created {len(categories)} Category nodes")

            # Create Product nodes + BELONGS_TO edges
            for prod in products:
                session.run(
                    """
                    CREATE (p:Product {id: $id, name: $name, price: $price, category: $category})
                    """,
                    id=prod['id'], name=prod['name'],
                    price=prod.get('price', 0),
                    category=prod.get('category', '')
                )
                cat_id = prod.get('category_id')
                if cat_id:
                    session.run(
                        """
                        MATCH (p:Product {id: $pid}), (c:Category {id: $cid})
                        CREATE (p)-[:BELONGS_TO]->(c)
                        """,
                        pid=prod['id'], cid=cat_id
                    )
            logger.info(f"Created {len(products)} Product nodes")

            # Create User nodes and behavior edges
            from collections import defaultdict
            user_product_actions = defaultdict(lambda: defaultdict(lambda: {'view': 0, 'click': 0, 'add_to_cart': 0, 'purchase': 0}))
            user_ids = set()
            for b in behaviors:
                uid = b['user_id']
                pid = b['product_id']
                action = b['action']
                user_ids.add(uid)
                if action in ('view', 'click'):
                    user_product_actions[uid][pid]['view'] += 1
                elif action == 'add_to_cart':
                    user_product_actions[uid][pid]['add_to_cart'] += 1
                elif action == 'purchase':
                    user_product_actions[uid][pid]['purchase'] += 1

            for uid in user_ids:
                session.run("CREATE (u:User {id: $id})", id=uid)

            for uid, products_map in user_product_actions.items():
                for pid, counts in products_map.items():
                    weight = (ALPHA * counts['view'] +
                              BETA * counts['add_to_cart'] +
                              GAMMA * counts['purchase'])
                    if counts['view'] > 0:
                        session.run(
                            """
                            MATCH (u:User {id: $uid}), (p:Product {id: $pid})
                            CREATE (u)-[:VIEWED {count: $count, weight: $weight}]->(p)
                            """,
                            uid=uid, pid=pid, count=counts['view'], weight=ALPHA * counts['view']
                        )
                    if counts['add_to_cart'] > 0:
                        session.run(
                            """
                            MATCH (u:User {id: $uid}), (p:Product {id: $pid})
                            CREATE (u)-[:ADDED_TO_CART {count: $count, weight: $weight}]->(p)
                            """,
                            uid=uid, pid=pid, count=counts['add_to_cart'], weight=BETA * counts['add_to_cart']
                        )
                    if counts['purchase'] > 0:
                        session.run(
                            """
                            MATCH (u:User {id: $uid}), (p:Product {id: $pid})
                            CREATE (u)-[:PURCHASED {count: $count, weight: $weight}]->(p)
                            """,
                            uid=uid, pid=pid, count=counts['purchase'], weight=GAMMA * counts['purchase']
                        )

            logger.info(f"Created {len(user_ids)} User nodes with behavior edges")

            # Build SIMILAR edges between Products (same category)
            session.run(
                """
                MATCH (p1:Product)-[:BELONGS_TO]->(c:Category)<-[:BELONGS_TO]-(p2:Product)
                WHERE p1.id < p2.id
                CREATE (p1)-[:SIMILAR {score: 1.0, reason: 'same_category'}]->(p2)
                CREATE (p2)-[:SIMILAR {score: 1.0, reason: 'same_category'}]->(p1)
                """
            )

            # Build SIMILAR edges based on co-purchase patterns
            session.run(
                """
                MATCH (u:User)-[:PURCHASED]->(p1:Product), (u)-[:PURCHASED]->(p2:Product)
                WHERE p1.id < p2.id
                WITH p1, p2, COUNT(u) AS co_buyers
                WHERE co_buyers >= 1
                MERGE (p1)-[s:SIMILAR]->(p2)
                  ON CREATE SET s.score = co_buyers * 0.5, s.reason = 'co_purchase'
                  ON MATCH SET s.score = s.score + co_buyers * 0.5
                MERGE (p2)-[s2:SIMILAR]->(p1)
                  ON CREATE SET s2.score = co_buyers * 0.5, s2.reason = 'co_purchase'
                  ON MATCH SET s2.score = s2.score + co_buyers * 0.5
                """
            )
            logger.info("Built SIMILAR edges from categories and co-purchases")

        return {
            'success': True,
            'users': len(user_ids),
            'products': len(products),
            'categories': len(categories),
            'behaviors': len(behaviors),
        }

    # ── Query / Recommendation ──────────────────────────────────────────

    def get_similar_products(self, product_id, limit=10):
        """
        MATCH (p:Product {id: pid})-[:SIMILAR]->(rec:Product)
        RETURN rec ORDER BY score DESC
        """
        if not self._connect():
            return []
        with self._driver.session() as session:
            result = session.run(
                """
                MATCH (p:Product {id: $pid})-[s:SIMILAR]->(rec:Product)
                RETURN rec.id AS product_id, rec.name AS name, s.score AS score
                ORDER BY s.score DESC
                LIMIT $limit
                """,
                pid=product_id, limit=limit
            )
            return [(r['product_id'], r['score']) for r in result]

    def get_user_recommendations(self, user_id, limit=10):
        """
        Recommend products based on graph traversal:
        User -[:PURCHASED|VIEWED]-> Product -[:SIMILAR]-> Recommendation
        Exclude already purchased products.
        """
        if not self._connect():
            return []
        with self._driver.session() as session:
            result = session.run(
                """
                MATCH (u:User {id: $uid})-[r:PURCHASED|VIEWED|ADDED_TO_CART]->(p:Product)-[s:SIMILAR]->(rec:Product)
                WHERE NOT EXISTS { MATCH (u)-[:PURCHASED]->(rec) }
                WITH rec, SUM(r.weight * s.score) AS total_score
                RETURN rec.id AS product_id, rec.name AS name, total_score
                ORDER BY total_score DESC
                LIMIT $limit
                """,
                uid=user_id, limit=limit
            )
            return [(r['product_id'], r['total_score']) for r in result]

    def get_products_by_category_graph(self, product_id, limit=10):
        """
        Get products in the same category via graph traversal.
        """
        if not self._connect():
            return []
        with self._driver.session() as session:
            result = session.run(
                """
                MATCH (p:Product {id: $pid})-[:BELONGS_TO]->(c:Category)<-[:BELONGS_TO]-(rec:Product)
                WHERE rec.id <> $pid
                RETURN rec.id AS product_id, rec.name AS name, c.name AS category
                LIMIT $limit
                """,
                pid=product_id, limit=limit
            )
            return [(r['product_id'], 1.0) for r in result]

    def get_graph_stats(self):
        """Return graph statistics."""
        if not self._connect():
            return {'connected': False}
        with self._driver.session() as session:
            users = session.run("MATCH (u:User) RETURN COUNT(u) AS c").single()['c']
            products = session.run("MATCH (p:Product) RETURN COUNT(p) AS c").single()['c']
            categories = session.run("MATCH (c:Category) RETURN COUNT(c) AS c").single()['c']
            edges = session.run("MATCH ()-[r]->() RETURN COUNT(r) AS c").single()['c']
            return {
                'connected': True,
                'users': users,
                'products': products,
                'categories': categories,
                'total_edges': edges,
            }


# Singleton
neo4j_service = Neo4jService()
