"""
Transformer Encoder Recommender — Mô hình dự đoán sản phẩm tiếp theo dựa trên chuỗi hành vi.

Kiến trúc:
  Product Embedding(N+1, 64, padding_idx=0) + Action Embedding(6, 8, padding_idx=0)
  → concat(dim=72)
  → PositionalEmbedding(seq_len, 72)
  → TransformerEncoderLayer(d_model=72, nhead=2, dim_feedforward=128, dropout=0.4)
  → TransformerEncoder(num_layers=1)
  → Linear(72, N+1)

Trích xuất từ: app/ai/train_ai.py (class TransformerRecommender + training loop)
"""

import torch
import torch.nn as nn
import numpy as np

ACTION_MAP = {'view': 1, 'click': 2, 'search': 3, 'add_to_cart': 4, 'purchase': 5}
NUM_ACTIONS = len(ACTION_MAP) + 1  # 6 (0=padding)


class TransformerRecommender(nn.Module):
    """
    Transformer Encoder 1 layer với positional embedding.
    Dùng embedding_dim=64 (lớn hơn LSTM/GRU) để bù cho việc chỉ có 1 encoder layer.
    Dropout=0.4 cao hơn LSTM/GRU (0.3) để giảm overfitting vì self-attention
    dễ memorize trên dataset nhỏ.
    """
    def __init__(self, num_products, seq_len=10, embedding_dim=64, nhead=2,
                 hidden_dim=128, action_dim=8):
        super().__init__()
        self.seq_len = seq_len
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        d_model = embedding_dim + action_dim  # 64 + 8 = 72
        self.pos_embedding = nn.Embedding(seq_len, d_model)  # Learnable positional encoding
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
        emb = emb + self.pos_embedding(pos)  # Cộng positional embedding
        out = self.encoder(emb)
        return self.fc(out[:, -1, :])  # Lấy output tại position cuối


# ─── Training loop cho Transformer ────────────────────────────────────────────
def train_transformer(train_loader, val_loader, num_products, class_weights,
                      seq_len=10, epochs=50, lr=0.001, patience=7, device='cpu'):
    """
    Huấn luyện Transformer model — cùng pipeline với LSTM/GRU:
    weighted CrossEntropy + label smoothing, early stopping, LR scheduler, gradient clipping.
    """
    model = TransformerRecommender(num_products, seq_len=seq_len).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.1)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', patience=max(3, patience // 2), factor=0.5
    )

    history = {'train_loss': [], 'val_loss': [], 'train_acc': [], 'val_acc': []}
    best_state, best_hitrate5, best_val_loss = None, -1.0, float('inf')
    epochs_no_improve = 0

    for epoch in range(epochs):
        # === Training phase ===
        model.train()
        batch_losses, batch_accs = [], []
        for xp, xa, yb in train_loader:
            xp, xa, yb = xp.to(device), xa.to(device), yb.to(device)
            optimizer.zero_grad()
            logits = model(xp, xa)
            loss = criterion(logits, yb)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            batch_losses.append(loss.item())
            batch_accs.append((torch.argmax(logits, dim=1) == yb).float().mean().item())

        train_loss = float(np.mean(batch_losses))
        train_acc = float(np.mean(batch_accs))

        # === Validation phase ===
        model.eval()
        val_losses, val_accs = [], []
        with torch.no_grad():
            for xp, xa, yb in val_loader:
                xp, xa, yb = xp.to(device), xa.to(device), yb.to(device)
                logits = model(xp, xa)
                val_losses.append(criterion(logits, yb).item())
                val_accs.append((torch.argmax(logits, dim=1) == yb).float().mean().item())
                topk = torch.topk(logits, min(5, logits.size(1)), dim=1).indices
                hits = (topk == yb.unsqueeze(1)).any(dim=1).float().mean().item()

        val_loss = float(np.mean(val_losses))
        val_acc = float(np.mean(val_accs))
        scheduler.step(val_loss)

        history['train_loss'].append(train_loss)
        history['val_loss'].append(val_loss)
        history['train_acc'].append(train_acc)
        history['val_acc'].append(val_acc)

        # === Early stopping theo HitRate@5 ===
        cur_hitrate5 = hits
        if cur_hitrate5 > best_hitrate5 or \
           (abs(cur_hitrate5 - best_hitrate5) < 1e-8 and val_loss < best_val_loss):
            best_hitrate5 = cur_hitrate5
            best_val_loss = val_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            epochs_no_improve = 0
        else:
            epochs_no_improve += 1

        if epochs_no_improve >= patience:
            break

    if best_state:
        model.load_state_dict(best_state)
    return model, history, best_state
