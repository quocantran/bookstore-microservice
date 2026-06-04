import os
import threading
import logging
from django.apps import AppConfig as DjangoAppConfig

logger = logging.getLogger(__name__)


class AppConfig(DjangoAppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'app'

    def ready(self):
        # Prevent duplicate warmup in fork/reload scenarios.
        if os.environ.get('RAG_WARMUP_STARTED') == '1':
            return
        os.environ['RAG_WARMUP_STARTED'] = '1'

        def _warmup_rag():
            try:
                from .ai.rag_service import rag_service
                ok = rag_service._ensure_loaded()
                if ok:
                    logger.info("RAG warmup complete.")
                else:
                    logger.info("RAG warmup skipped (index/model not built yet).")
            except Exception as e:
                logger.warning(f"RAG warmup failed: {e}")

        threading.Thread(target=_warmup_rag, daemon=True, name='rag-warmup').start()
