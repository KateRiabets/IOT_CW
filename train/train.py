import json
import ast
import pandas as pd
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader
from sklearn.model_selection import train_test_split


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
    df = pd.read_csv("watermelon_dataset.csv")

    # --------------------------
    #  TRAIN / TEST — ровно 3 теста
    # --------------------------
    test_df = df.sample(n=3, random_state=42)
    train_df = df.drop(test_df.index)

    train_ds = WatermelonDS(train_df)
    test_ds  = WatermelonDS(test_df)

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
