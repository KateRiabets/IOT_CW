import json
import ast
import os
import pandas as pd
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader


# --------------------------
#  DATASET
# --------------------------

class WatermelonDS(Dataset):
    """
    X = [20 фич импеданса (real/imag на 10 частотах) + 16 фич эмбеддинга пользователя] = 36
    y = [juicy, crunch, sweet, rating] = 4
    """
    def __init__(self, df: pd.DataFrame):
        self.X = []
        self.y = []

        for _, row in df.iterrows():
            # --- импеданс ---
            imp_str = row["impedance"]
            imp = json.loads(imp_str)
            points = imp["points"]   # список длиной 10

            feat = []
            for p in points:
                feat.append(float(p["real"]))
                feat.append(float(p["imag"]))
            # сейчас feat длиной 20

            # --- user embedding ---
            emb_str = row["user_embedding"]
            emb = ast.literal_eval(emb_str)  # "[0,0,...]" -> list
            emb = list(emb)[:16]
            while len(emb) < 16:
                emb.append(0.0)

            feat += emb   # итого 36 фич

            # --- таргет: 4 выхода ---
            y_vec = [
                float(row["juicy"]),
                float(row["crunch"]),
                float(row["sweet"]),
                float(row["rating"]),
            ]

            self.X.append(feat)
            self.y.append(y_vec)

        self.X = torch.tensor(self.X, dtype=torch.float32)
        self.y = torch.tensor(self.y, dtype=torch.float32)

    def __len__(self):
        return len(self.X)

    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]


# --------------------------
#  MODEL
# --------------------------

class WatermelonNet(nn.Module):
    """
    Вход: 36 фич (20 импеданс + 16 эмбеддинг)
    Выход: 4 числа (juicy, crunch, sweet, rating)
    """
    def __init__(self):
        super().__init__()
        self.mlp = nn.Sequential(
            nn.Linear(36, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, 4)
        )

    def forward(self, x):
        return self.mlp(x)


# --------------------------
#  LOAD DATA
# --------------------------

def main():
    # Если есть расширенный датасет — берём его, иначе старый файл
    csv_path = "watermelon_dataset_extended.csv" if os.path.exists("watermelon_dataset_extended.csv") else "watermelon_dataset.csv"
    df = pd.read_csv(csv_path)

    # --------------------------
    #  TRAIN / TEST — 20% в test
    # --------------------------
    test_df = df.sample(frac=0.2, random_state=42)
    train_df = df.drop(test_df.index)
    train_df = train_df.reset_index(drop=True)
    test_df = test_df.reset_index(drop=True)
    train_ds = WatermelonDS(train_df)
    test_ds  = WatermelonDS(test_df)

    # --------------------------
    #  NORMALIZE INPUTS (z-score)
    # --------------------------
    # Делаем стандартизацию по TRAIN (без утечки в test):
    # X_norm = (X - mean_train) / std_train  (по каждой из 36 фич)
    mu = train_ds.X.mean(dim=0)
    std = train_ds.X.std(dim=0, unbiased=False)
    std[std < 1e-8] = 1.0  # защита от деления на 0 (напр., embedding = константа)

    train_ds.X = (train_ds.X - mu) / std
    test_ds.X  = (test_ds.X  - mu) / std

    print(
        "Input norm: per-feature z-score (train mean/std). "
        f"Train X min/max after norm: {train_ds.X.min().item():.3f}/{train_ds.X.max().item():.3f}"
    )

    # чтобы на инференсе нормализовать так же, как при обучении
    torch.save({"mu": mu, "std": std}, "norm_stats.pt")
    print("✅ Saved normalization stats to norm_stats.pt")

    train_loader = DataLoader(train_ds, batch_size=4, shuffle=True)
    test_loader  = DataLoader(test_ds,  batch_size=4)

    print("Train samples:", len(train_ds), " Test samples:", len(test_ds))

    # --------------------------
    #  TRAIN
    # --------------------------

    model = WatermelonNet()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    loss_fn = nn.MSELoss()

    EPOCHS = 400  # данных мало, поэтому побольше эпох

    for epoch in range(EPOCHS):
        model.train()
        total_loss = 0.0

        for X_batch, y_batch in train_loader:
            optimizer.zero_grad()
            pred = model(X_batch)
            loss = loss_fn(pred, y_batch)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()

        if (epoch + 1) % 50 == 0:
            print(f"Epoch {epoch+1}/{EPOCHS}  loss={total_loss:.4f}")

    # --------------------------
    #  EVAL
    # --------------------------

    model.eval()
    test_loss = 0.0
    with torch.no_grad():
        for X_batch, y_batch in test_loader:
            pred = model(X_batch)
            loss = loss_fn(pred, y_batch)
            test_loss += loss.item()

    print("TEST LOSS:", test_loss)

    # --------------------------
    #  SAVE MODEL
    # --------------------------

    torch.save(model.state_dict(), "model.pt")
    print("✅ Model saved to model.pt")


if __name__ == "__main__":
    main()