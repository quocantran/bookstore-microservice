"""
LSTM Recommender — Mô hình dự đoán sản phẩm tiếp theo dựa trên chuỗi hành vi.

Kiến trúc:
  Product Embedding(N+1, 32, padding_idx=0) + Action Embedding(6, 8, padding_idx=0)
  → concat(dim=40)
  → LSTM(input=40, hidden=64, num_layers=2, dropout=0.3, batch_first=True)
  → Linear(64, N+1)

Trích xuất từ: app/ai/train_ai.py (class LSTMRecommender + training loop)
"""

import torch
import torch.nn as nn
import numpy as np
from torch.utils.data import DataLoader, TensorDataset

ACTION_MAP = {'view': 1, 'click': 2, 'search': 3, 'add_to_cart': 4, 'purchase': 5}
NUM_ACTIONS = len(ACTION_MAP) + 1  # 6 (0=padding)


class LSTMRecommender(nn.Module):
    """
    2-layer LSTM với product + action embedding.
    Input:  x_prod (batch, seq_len) — chuỗi product index
            x_act  (batch, seq_len) — chuỗi action index
    Output: logits (batch, num_products+1) — xác suất từng sản phẩm
    """
    def __init__(self, num_products, embedding_dim=32, hidden_dim=64, action_dim=8):
        super().__init__()
        self.num_products = num_products
        self.product_emb = nn.Embedding(num_products + 1, embedding_dim, padding_idx=0)
        self.action_emb = nn.Embedding(NUM_ACTIONS, action_dim, padding_idx=0)
        combined = embedding_dim + action_dim  # 32 + 8 = 40
        self.lstm = nn.LSTM(combined, hidden_dim, batch_first=True, num_layers=2, dropout=0.3)
        self.fc = nn.Linear(hidden_dim, num_products + 1)

    def forward(self, x_prod, x_act):
        emb = torch.cat([self.product_emb(x_prod), self.action_emb(x_act)], dim=-1)
        out, _ = self.lstm(emb)
        return self.fc(out[:, -1, :])  # Lấy output tại time-step cuối


# ─── Training loop cho LSTM ────────────────────────────────────────────────────
def train_lstm(train_loader, val_loader, num_products, class_weights,
               epochs=50, lr=0.001, patience=7, device='cpu'):
    """
    Huấn luyện LSTM model với weighted CrossEntropy + label smoothing,
    early stopping theo HitRate@5, LR scheduler, gradient clipping.
    """
    model = LSTMRecommender(num_products).to(device)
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
            nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)  # Gradient clipping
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
                # Tính HitRate@5
                topk = torch.topk(logits, min(5, logits.size(1)), dim=1).indices
                hits = (topk == yb.unsqueeze(1)).any(dim=1).float().mean().item()

        val_loss = float(np.mean(val_losses))
        val_acc = float(np.mean(val_accs))
        scheduler.step(val_loss)  # Giảm LR khi val_loss plateau

        history['train_loss'].append(train_loss)
        history['val_loss'].append(val_loss)
        history['train_acc'].append(train_acc)
        history['val_acc'].append(val_acc)

        # === Early stopping theo HitRate@5, tie-break bằng val_loss ===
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
            break  # Early stopping

    if best_state:
        model.load_state_dict(best_state)
    return model, history, best_state
