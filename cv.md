Technologies used:
Back-end: Django 4.2, Django REST Framework 3.14, PostgreSQL 16, MySQL 8.0, Neo4j 5.21, Apache Kafka 3.7 (KRaft), Debezium CDC 2.5, PyTorch 2.0+, FAISS, Sentence-Transformers (paraphrase-multilingual-MiniLM-L12-v2), Google Gemini 2.5 Flash, PyJWT, Waitress, Swagger/drf-yasg, Docker Compose, Kubernetes.
Front-end: React 18, Vite 5, React Router 6, Axios, Recharts, React Hot Toast, React Icons.
Main features:
Architected a Microservices platform with 10 independent Django REST services, 1 API Gateway, and 1 React SPA, each owning its own database (Database-per-Service), communicating via pure REST + event-driven Kafka.
Implemented Event-Driven Saga Choreography using Transactional Outbox Pattern + Debezium CDC + Kafka: order creation atomically writes to DB and outbox table in a single transaction, Debezium captures WAL changes and publishes to Kafka topics, downstream services (payment, shipping, stock, cart) react asynchronously.
Built a Hybrid AI Recommendation Engine combining 3 AI sources with weighted scoring (0.40×LSTM + 0.35×Neo4j Graph + 0.25×RAG): benchmarks LSTM, GRU, and Transformer Encoder on user behavior sequences, auto-selects best model by HitRate@5, and integrates Neo4j Knowledge Graph traversal for collaborative filtering.
Developed a RAG-based AI Chatbot with FAISS vector search (384-dim multilingual embeddings) + Google Gemini LLM generation, featuring intent classification, Vietnamese query expansion, price constraint parsing, multi-turn chat memory, and 3-tier fallback (Gemini → dynamic templates → TF-IDF).
Designed a Neo4j Knowledge Graph with weighted behavior edges (view=1, add_to_cart=3, purchase=5), co-purchase pattern detection via Cypher traversal, and SIMILAR edge construction for graph-based recommendations.
Implemented Stateless JWT Authentication + RBAC at the API Gateway layer with zero-DB-hit token verification, role-based decorators (ADMIN/SENIOR_STAFF/STAFF/CUSTOMER), and silent token refresh flow.
Built a full E-commerce Order Lifecycle with Kafka-driven saga: order placement triggers stock reservation, shipment creation, and payment tracking across services, with compensating transactions on failure (stock rollback on cancel/payment failure).
Developed Idempotent Kafka Consumers using processed_events table with UNIQUE constraint on event_id, ensuring exactly-once processing semantics and safe message retries across all downstream services.
Containerized the entire system with Docker Compose (14 services + 4 databases + Kafka + Debezium) and created Kubernetes manifests for production deployment.
