"""
Sequence models for next-product prediction.

This module now benchmarks 3 deep learning models on the same dataset:
  1) LSTM
  2) GRU
  3) Transformer Encoder

Improvements over v1:
  - Action embedding (view/click/add_to_cart/purchase) alongside product embedding
  - Configurable seq_len (default 10)
  - Early stopping with patience
  - Learning rate scheduler (ReduceLROnPlateau)
  - Weighted CrossEntropyLoss for class imbalance
  - Gradient clipping
  - Label smoothing
  - Top-K metrics: HitRate@K, NDCG@K
  - Stronger Transformer regularization
"""
import json
import logging
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import torch
import torch.nn as nn
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, TensorDataset

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent.parent.parent / 'ai_models'
MODEL_PATH = MODEL_DIR / 'lstm_recommender.pth'
METADATA_PATH = MODEL_DIR / 'lstm_metadata.json'

ACTION_MAP = {'view': 1, 'click': 2, 'search': 3, 'add_to_cart': 4, 'purchase': 5}
NUM_ACTIONS = len(ACTION_MAP) + 1


class LSTMRecommender(nn.Module):
    def __init__(self, num_products, embedding_dim=32, hidden_dim=64, action_dim=8):
        super().__init__()
        self.num_products = num_products
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        combined = embedding_dim + action_dim
        self.lstm = nn.LSTM(combined, hidden_dim, batch_first=True, num_layers=2, dropout=0.3)
        self.fc = nn.Linear(hidden_dim, num_products + 1)

    def forward(self, x_prod, x_act):
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        out, _ = self.lstm(emb)
        return self.fc(out[:, -1, :])


class GRURecommender(nn.Module):
    def __init__(self, num_products, embedding_dim=32, hidden_dim=64, action_dim=8):
        super().__init__()
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        combined = embedding_dim + action_dim
        self.gru = nn.GRU(combined, hidden_dim, batch_first=True, num_layers=2, dropout=0.3)
        self.fc = nn.Linear(hidden_dim, num_products + 1)

    def forward(self, x_prod, x_act):
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        out, _ = self.gru(emb)
        return self.fc(out[:, -1, :])


class TransformerRecommender(nn.Module):
    def __init__(self, num_products, seq_len=10, embedding_dim=64, nhead=2, hidden_dim=128, action_dim=8):
        super().__init__()
        self.seq_len = seq_len
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        d_model = embedding_dim + action_dim
        self.pos_embedding = nn.Embedding(seq_len, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=nhead, dim_feedforward=hidden_dim,
            dropout=0.4, batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=1)
        self.fc = nn.Linear(d_model, num_products + 1)

    def forward(self, x_prod, x_act):
        bsz = x_prod.size(0)
        pos = torch.arange(self.seq_len, device=x_prod.device).unsqueeze(0).expand(bsz, -1)
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        emb = emb + self.pos_embedding(pos)
        out = self.encoder(emb)
        return self.fc(out[:, -1, :])


class LSTMService:
    def __init__(self):
        self.model = None
        self.product_to_idx = {}
        self.idx_to_product = {}
        self.seq_len = 10
        self.architecture = 'lstm'
        self._loaded = False
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'

    def _build_model(self, architecture, num_products):
        arch = (architecture or 'lstm').lower()
        if arch == 'gru':
            return GRURecommender(num_products)
        if arch == 'transformer':
            return TransformerRecommender(num_products, seq_len=self.seq_len)
        return LSTMRecommender(num_products)

    @staticmethod
    def _accuracy(logits, targets):
        return (torch.argmax(logits, dim=1) == targets).float().mean().item()

    @staticmethod
    def _topk_metrics(logits, targets, k_values=(5, 10)):
        metrics = {}
        for k in k_values:
            actual_k = min(k, logits.size(1))
            topk_preds = torch.topk(logits, actual_k, dim=1).indices
            hits = (topk_preds == targets.unsqueeze(1)).any(dim=1).float()
            metrics[f'hitrate@{k}'] = hits.mean().item()
            match_positions = (topk_preds == targets.unsqueeze(1)).nonzero(as_tuple=False)
            ndcg_sum = 0.0
            if len(match_positions) > 0:
                ranks = match_positions[:, 1].float()
                ndcg_sum = (1.0 / torch.log2(ranks + 2)).sum().item()
            metrics[f'ndcg@{k}'] = ndcg_sum / len(targets) if len(targets) > 0 else 0.0
        return metrics

    def _evaluate(self, model, loader, criterion):
        model.eval()
        losses, accs = [], []
        all_true, all_pred = [], []
        all_topk = defaultdict(list)
        with torch.no_grad():
            for xp, xa, yb in loader:
                xp, xa, yb = xp.to(self.device), xa.to(self.device), yb.to(self.device)
                logits = model(xp, xa)
                losses.append(criterion(logits, yb).item())
                accs.append(self._accuracy(logits, yb))
                all_true.extend(yb.cpu().numpy().tolist())
                all_pred.extend(torch.argmax(logits, dim=1).cpu().numpy().tolist())
                tk = self._topk_metrics(logits, yb)
                for key, val in tk.items():
                    all_topk[key].append(val)
        return {
            'loss': float(np.mean(losses)) if losses else 0.0,
            'acc': float(np.mean(accs)) if accs else 0.0,
            'y_true': all_true, 'y_pred': all_pred,
            **{k: float(np.mean(v)) for k, v in all_topk.items()},
        }

    def _split_dataset(self, X_prod, X_act, y_data):
        Xp, Xa = np.array(X_prod, dtype=np.int64), np.array(X_act, dtype=np.int64)
        y = np.array(y_data, dtype=np.int64)
        if len(Xp) < 12:
            raise ValueError('Not enough sequences to split train/val/test')
        Xp_train, Xp_tmp, Xa_train, Xa_tmp, y_train, y_tmp = train_test_split(
            Xp, Xa, y, test_size=0.30, random_state=42, shuffle=True)
        Xp_val, Xp_test, Xa_val, Xa_test, y_val, y_test = train_test_split(
            Xp_tmp, Xa_tmp, y_tmp, test_size=0.50, random_state=42, shuffle=True)
        return Xp_train, Xp_val, Xp_test, Xa_train, Xa_val, Xa_test, y_train, y_val, y_test

    @staticmethod
    def _dataset_preview_rows(X_prod, X_act, y_data, idx_to_product, rows=20):
        preview = []
        for i in range(min(rows, len(X_prod))):
            seq_raw = [idx_to_product.get(v) for v in X_prod[i] if v != 0]
            act_raw = [next((a for a, idx in ACTION_MAP.items() if idx == v), '?') for v in X_act[i] if v != 0]
            preview.append({
                'row': i + 1,
                'x_sequence_product_ids': seq_raw,
                'x_actions': act_raw,
                'y_target_idx': int(y_data[i]),
                'y_target_product_id': idx_to_product.get(int(y_data[i])),
            })
        return preview

    def _plot_dataset_artifacts(self, behaviors, user_seqs, dataset_preview, report_dir):
        report_dir.mkdir(parents=True, exist_ok=True)
        action_counts = defaultdict(int)
        for b in behaviors:
            action_counts[b.get('action', 'unknown')] += 1

        plt.figure(figsize=(8, 4))
        sns.barplot(x=list(action_counts.keys()), y=list(action_counts.values()))
        plt.title('Dataset Action Distribution')
        plt.tight_layout()
        plt.savefig(report_dir / 'dataset_action_distribution.png')
        plt.close()

        seq_lengths = [len(v) for v in user_seqs.values()]
        plt.figure(figsize=(8, 4))
        sns.histplot(seq_lengths, bins=min(20, max(5, len(set(seq_lengths)))))
        plt.title('User Sequence Length Distribution')
        plt.tight_layout()
        plt.savefig(report_dir / 'dataset_sequence_length_distribution.png')
        plt.close()

        fig, ax = plt.subplots(figsize=(16, 8))
        ax.axis('off')
        headers = ['row', 'x_sequence_product_ids', 'x_actions', 'y_target_product_id']
        table_rows = [[r['row'], str(r['x_sequence_product_ids']), str(r['x_actions']),
                        r['y_target_product_id']] for r in dataset_preview]
        table = ax.table(cellText=table_rows, colLabels=headers, loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.25)
        plt.title('Dataset Preview (Top 20 rows)', pad=16)
        plt.tight_layout()
        plt.savefig(report_dir / 'dataset_preview_20_rows.png')
        plt.close()

    def _plot_training_curves(self, histories, report_dir):
        report_dir.mkdir(parents=True, exist_ok=True)
        for name, h in histories.items():
            epochs = list(range(1, len(h['train_loss']) + 1))
            fig, axes = plt.subplots(1, 2, figsize=(12, 4))
            axes[0].plot(epochs, h['train_loss'], label='loss')
            axes[0].plot(epochs, h['val_loss'], label='val_loss')
            axes[0].set_title(f'{name.upper()} Loss')
            axes[0].set_xlabel('Epoch')
            axes[0].legend()
            axes[1].plot(epochs, h['train_acc'], label='acc')
            axes[1].plot(epochs, h['val_acc'], label='val_acc')
            axes[1].set_title(f'{name.upper()} Accuracy')
            axes[1].set_xlabel('Epoch')
            axes[1].legend()
            plt.tight_layout()
            plt.savefig(report_dir / f'training_curves_{name}.png')
            plt.close()

        model_names = list(histories.keys())
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        for name in model_names:
            epochs = list(range(1, len(histories[name]['train_loss']) + 1))
            axes[0, 0].plot(epochs, histories[name]['train_loss'], label=name)
            axes[0, 1].plot(epochs, histories[name]['val_loss'], label=name)
            axes[1, 0].plot(epochs, histories[name]['train_acc'], label=name)
            axes[1, 1].plot(epochs, histories[name]['val_acc'], label=name)
        axes[0, 0].set_title('Loss')
        axes[0, 1].set_title('Val Loss')
        axes[1, 0].set_title('Accuracy')
        axes[1, 1].set_title('Val Accuracy')
        for ax in axes.flat:
            ax.set_xlabel('Epoch')
            ax.legend()
        plt.tight_layout()
        plt.savefig(report_dir / 'model_comparison_accuracy_loss_val_metrics.png')
        plt.close()

    def _plot_topk_comparison(self, benchmark, report_dir):
        report_dir.mkdir(parents=True, exist_ok=True)
        model_names = list(benchmark.keys())
        metrics = ['hitrate@5', 'hitrate@10', 'ndcg@5', 'ndcg@10']
        fig, axes = plt.subplots(1, len(metrics), figsize=(5 * len(metrics), 5))
        for i, metric in enumerate(metrics):
            vals = [benchmark[m].get(metric, 0) for m in model_names]
            axes[i].bar(model_names, vals, color=['#4CAF50', '#2196F3', '#FF9800'])
            axes[i].set_title(metric.upper())
            axes[i].set_ylim(0, 1)
            for j, v in enumerate(vals):
                axes[i].text(j, v + 0.02, f'{v:.3f}', ha='center', fontsize=9)
        plt.tight_layout()
        plt.savefig(report_dir / 'topk_metrics_comparison.png')
        plt.close()

    def _plot_class_distribution(self, y_data, idx_to_product, report_dir):
        report_dir.mkdir(parents=True, exist_ok=True)
        from collections import Counter
        counts = Counter(y_data)
        labels = [str(idx_to_product.get(k, k)) for k in sorted(counts.keys())]
        values = [counts[k] for k in sorted(counts.keys())]
        plt.figure(figsize=(max(10, len(labels) * 0.5), 5))
        plt.bar(range(len(labels)), values, color='steelblue')
        plt.xticks(range(len(labels)), labels, rotation=45, ha='right', fontsize=7)
        plt.title('Target Class Distribution')
        plt.xlabel('Product ID')
        plt.ylabel('Count')
        plt.tight_layout()
        plt.savefig(report_dir / 'class_distribution.png')
        plt.close()

    def _plot_confusion_matrix(self, y_true, y_pred, title, output_path):
        labels = sorted(set(y_true) | set(y_pred))
        if not labels:
            return
        cm = confusion_matrix(y_true, y_pred, labels=labels)
        plt.figure(figsize=(10, 8))
        sns.heatmap(cm, cmap='Blues')
        plt.title(title)
        plt.xlabel('Predicted class index')
        plt.ylabel('True class index')
        plt.tight_layout()
        plt.savefig(output_path)
        plt.close()

    # ═══════════════════════════════════════════════════════════════
    #  PART 2: _ensure_loaded, train, predict — will be added next
    # ═══════════════════════════════════════════════════════════════

    def _ensure_loaded(self):
        """Lazy-load model from disk."""
        if self._loaded:
            return self.model is not None
        self._loaded = True
        if MODEL_PATH.exists() and METADATA_PATH.exists():
            try:
                with open(METADATA_PATH, 'r') as f:
                    meta = json.load(f)
                self.product_to_idx = {int(k): v for k, v in meta['product_to_idx'].items()}
                self.idx_to_product = {v: int(k) for k, v in self.product_to_idx.items()}
                self.seq_len = meta.get('seq_len', 10)
                self.architecture = meta.get('best_model', meta.get('architecture', 'lstm'))
                num_products = meta['num_products']
                self.model = self._build_model(self.architecture, num_products).to(self.device)
                self.model.load_state_dict(torch.load(MODEL_PATH, map_location=self.device, weights_only=True))
                self.model.eval()
                logger.info(f"Sequence model loaded: arch={self.architecture}, products={num_products}, seq_len={self.seq_len}")
                return True
            except Exception as e:
                logger.error(f"Failed to load LSTM model: {e}")
                self.model = None
                return False
        else:
            logger.info("LSTM model not yet trained — no model file found.")
            return False

    def train(self, behaviors, epochs=50, lr=0.001, seq_len=None, batch_size=32, patience=7):
        """
        Train and compare 3 deep models (LSTM, GRU, Transformer), select best.
        Now with: action embedding, early stopping, LR scheduler, weighted loss,
        gradient clipping, label smoothing, TopK-based model selection.
        """
        if seq_len is not None:
            self.seq_len = seq_len

        user_seqs = defaultdict(list)
        for b in sorted(behaviors, key=lambda i: (i.get('user_id'), str(i.get('timestamp', '')))):
            user_seqs[b['user_id']].append({
                'product_id': int(b['product_id']),
                'action': b.get('action', 'view'),
            })

        all_products = sorted(set(item['product_id'] for seq in user_seqs.values() for item in seq))
        if len(all_products) < 2:
            return {'error': 'Not enough products to train', 'num_products': len(all_products)}

        self.product_to_idx = {pid: idx + 1 for idx, pid in enumerate(all_products)}
        self.idx_to_product = {idx: pid for pid, idx in self.product_to_idx.items()}
        num_products = len(all_products)

        X_prod, X_act, y_data = [], [], []
        for user_id, seq in user_seqs.items():
            if len(seq) < 2:
                continue
            for i in range(1, len(seq)):
                start = max(0, i - self.seq_len)
                window = seq[start:i]
                prod_seq = [self.product_to_idx[item['product_id']] for item in window]
                act_seq = [ACTION_MAP.get(item['action'], 1) for item in window]
                pad_len = self.seq_len - len(prod_seq)
                X_prod.append([0] * pad_len + prod_seq)
                X_act.append([0] * pad_len + act_seq)
                y_data.append(self.product_to_idx[seq[i]['product_id']])

        if len(X_prod) < 12:
            return {'error': 'Not enough sequences to train', 'num_sequences': len(X_prod)}

        try:
            Xp_tr, Xp_val, Xp_te, Xa_tr, Xa_val, Xa_te, y_tr, y_val, y_te = \
                self._split_dataset(X_prod, X_act, y_data)
        except ValueError as e:
            return {'error': str(e), 'num_sequences': len(X_prod)}

        bs = min(batch_size, len(Xp_tr))
        def _make_loader(xp, xa, y, shuffle):
            return DataLoader(TensorDataset(
                torch.tensor(xp, dtype=torch.long),
                torch.tensor(xa, dtype=torch.long),
                torch.tensor(y, dtype=torch.long),
            ), batch_size=bs, shuffle=shuffle)

        train_loader = _make_loader(Xp_tr, Xa_tr, y_tr, True)
        val_loader = _make_loader(Xp_val, Xa_val, y_val, False)
        test_loader = _make_loader(Xp_te, Xa_te, y_te, False)

        report_dir = MODEL_DIR / 'reports'
        dataset_preview = self._dataset_preview_rows(X_prod, X_act, y_data, self.idx_to_product, rows=20)
        self._plot_dataset_artifacts(behaviors, user_seqs, dataset_preview, report_dir)
        self._plot_class_distribution(y_data, self.idx_to_product, report_dir)

        class_counts = np.bincount(np.array(y_data, dtype=np.int64), minlength=num_products + 1).astype(np.float32)
        class_counts[class_counts == 0] = 1.0
        weights = 1.0 / class_counts
        weights[0] = 0.0
        weights = weights / weights.sum() * len(weights)
        class_weights = torch.tensor(weights, dtype=torch.float32).to(self.device)

        candidate_models = ['lstm', 'gru', 'transformer']
        benchmark, histories = {}, {}
        best_name, best_state = None, None
        best_hitrate5 = -1.0

        for name in candidate_models:
            model = self._build_model(name, num_products).to(self.device)
            optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
            criterion = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.1)
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer, mode='min', patience=max(3, patience // 2), factor=0.5)
            history = {'train_loss': [], 'val_loss': [], 'train_acc': [], 'val_acc': []}

            local_best_state, local_best_hitrate5 = None, -1.0
            local_best_val_loss = float('inf')
            epochs_no_improve = 0

            for epoch in range(epochs):
                model.train()
                batch_losses, batch_accs = [], []
                for xp, xa, yb in train_loader:
                    xp, xa, yb = xp.to(self.device), xa.to(self.device), yb.to(self.device)
                    optimizer.zero_grad()
                    logits = model(xp, xa)
                    loss = criterion(logits, yb)
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                    optimizer.step()
                    batch_losses.append(loss.item())
                    batch_accs.append(self._accuracy(logits, yb))

                train_loss = float(np.mean(batch_losses))
                train_acc = float(np.mean(batch_accs))
                val_m = self._evaluate(model, val_loader, criterion)
                scheduler.step(val_m['loss'])

                history['train_loss'].append(train_loss)
                history['val_loss'].append(val_m['loss'])
                history['train_acc'].append(train_acc)
                history['val_acc'].append(val_m['acc'])

                cur_hitrate5 = val_m.get('hitrate@5', 0)
                if cur_hitrate5 > local_best_hitrate5 or \
                   (abs(cur_hitrate5 - local_best_hitrate5) < 1e-8 and val_m['loss'] < local_best_val_loss):
                    local_best_hitrate5 = cur_hitrate5
                    local_best_val_loss = val_m['loss']
                    local_best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                    epochs_no_improve = 0
                else:
                    epochs_no_improve += 1

                if epochs_no_improve >= patience:
                    logger.info(f"{name}: early stopping at epoch {epoch + 1}")
                    break

            if local_best_state is not None:
                model.load_state_dict(local_best_state)
            test_m = self._evaluate(model, test_loader, criterion)

            benchmark[name] = {
                'val_acc_best': val_m.get('acc', 0),
                'val_loss_best': local_best_val_loss,
                'test_acc': test_m['acc'],
                'test_loss': test_m['loss'],
                'hitrate@5': test_m.get('hitrate@5', 0),
                'hitrate@10': test_m.get('hitrate@10', 0),
                'ndcg@5': test_m.get('ndcg@5', 0),
                'ndcg@10': test_m.get('ndcg@10', 0),
                'epochs_trained': len(history['train_loss']),
                'early_stopped': len(history['train_loss']) < epochs,
            }
            histories[name] = history

            if local_best_hitrate5 > best_hitrate5:
                best_hitrate5 = local_best_hitrate5
                best_name = name
                best_state = local_best_state
                self.model = model

        self._plot_training_curves(histories, report_dir)
        self._plot_topk_comparison(benchmark, report_dir)

        if best_name:
            test_best = self._evaluate(self.model, test_loader,
                                       nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.1))
            self._plot_confusion_matrix(
                test_best['y_true'], test_best['y_pred'],
                title=f'Confusion Matrix - Best Model ({best_name.upper()})',
                output_path=report_dir / 'confusion_matrix_best_model.png',
            )

        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        if best_state is None:
            return {'error': 'Failed to train any model'}
        torch.save(best_state, MODEL_PATH)
        meta = {
            'num_products': num_products,
            'product_to_idx': {str(k): v for k, v in self.product_to_idx.items()},
            'seq_len': self.seq_len,
            'architecture': best_name,
            'best_model': best_name,
            'epochs': epochs,
            'training_config': {
                'lr': lr, 'batch_size': bs, 'patience': patience,
                'label_smoothing': 0.1, 'weight_decay': 1e-4, 'grad_clip': 1.0,
            },
            'benchmark': benchmark,
            'num_sequences': len(X_prod),
            'split': {'train': int(len(Xp_tr)), 'val': int(len(Xp_val)), 'test': int(len(Xp_te))},
            'report_dir': str(report_dir),
        }
        with open(METADATA_PATH, 'w') as f:
            json.dump(meta, f, indent=2)

        self.architecture = best_name
        self.model = self._build_model(best_name, num_products).to(self.device)
        self.model.load_state_dict(torch.load(MODEL_PATH, map_location=self.device, weights_only=True))
        self.model.eval()
        self._loaded = True
        logger.info(f"Best model: {best_name} | hitrate@5={best_hitrate5:.4f}")

        return {
            'success': True,
            'best_model': best_name,
            'benchmark': benchmark,
            'dataset_preview': dataset_preview,
            'report_dir': str(report_dir),
            'num_products': num_products,
            'num_sequences': len(X_prod),
            'epochs': epochs,
            'split': {'train': int(len(Xp_tr)), 'val': int(len(Xp_val)), 'test': int(len(Xp_te))},
        }

    def predict(self, product_sequence, top_k=10, exclude_ids=None, actions=None):
        """
        Given a sequence of product IDs, predict next products.
        actions: optional list of action strings matching product_sequence.
        """
        if not self._ensure_loaded():
            return []

        exclude_ids = set(exclude_ids or [])
        seq = product_sequence[-self.seq_len:]
        idx_seq = [self.product_to_idx.get(pid, 0) for pid in seq]
        if actions:
            act_seq = [ACTION_MAP.get(a, 1) for a in actions[-self.seq_len:]]
        else:
            act_seq = [1] * len(idx_seq)

        pad_len = self.seq_len - len(idx_seq)
        x_prod = torch.tensor([[0] * pad_len + idx_seq], dtype=torch.long).to(self.device)
        x_act = torch.tensor([[0] * pad_len + act_seq], dtype=torch.long).to(self.device)

        with torch.no_grad():
            logits = self.model(x_prod, x_act)
            probs = torch.softmax(logits, dim=-1)[0].cpu()

        results = []
        for idx in torch.argsort(probs, descending=True):
            idx_val = idx.item()
            if idx_val == 0:
                continue
            pid = self.idx_to_product.get(idx_val)
            if pid and pid not in exclude_ids:
                results.append((pid, probs[idx_val].item()))
            if len(results) >= top_k:
                break
        return results


# Singleton
lstm_service = LSTMService()
