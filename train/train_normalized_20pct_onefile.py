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
        super().__init__()
        self.df = df.reset_index(drop=True)

        X_list = []
        y_list = []

        for _, row in self.df.iterrows():
            imp = json.loads(row["impedance"])
            points = imp["points"]

            feat = []
            for p in points:
                feat.append(float(p["real"]))
                feat.append(float(p["imag"]))
            # feat длиной 20

            emb_str = row["user_embedding"]
            emb = ast.literal_eval(emb_str)  # "[0,0,...]" -> list
            emb = list(emb)[:16]
            while len(emb) < 16:
                emb.append(0.0)

            feat += [float(x) for x in emb]  # итого 36

            y_vec = [
                float(row["juicy"]),
                float(row["crunch"]),
                float(row["sweet"]),
                float(row["rating"]),
            ]

            X_list.append(feat)
            y_list.append(y_vec)

        self.X = torch.tensor(X_list, dtype=torch.float32)
        self.y = torch.tensor(y_list, dtype=torch.float32)

    def __len__(self):
        return len(self.X)

    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]


# --------------------------
#  MODEL (нормализация внутри)
# --------------------------

class WatermelonNet(nn.Module):
    """
    Вход: 36 фич (20 импеданс + 16 эмбеддинг)
    Выход: 4 числа (juicy, crunch, sweet, rating)
    Нормализация: x_norm = (x - mu) / std, где mu/std посчитаны по TRAIN.
    """
    def __init__(self, mu: torch.Tensor, std: torch.Tensor):
        super().__init__()
        # сохраняем статистики как buffers -> попадут в state_dict => ОДИН файл модели
        self.register_buffer("mu", mu.clone().detach())
        self.register_buffer("std", std.clone().detach())

        self.mlp = nn.Sequential(
            nn.Linear(36, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, 4)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = (x - self.mu) / self.std
        return self.mlp(x)


# --------------------------
#  TRAIN / EVAL
# --------------------------

def train_one_epoch(model, loader, opt, loss_fn, device):
    model.train()
    total = 0.0
    for X, y in loader:
        X = X.to(device)
        y = y.to(device)
        pred = model(X)
        loss = loss_fn(pred, y)

        opt.zero_grad()
        loss.backward()
        opt.step()

        total += loss.item() * X.size(0)
    return total / len(loader.dataset)


@torch.no_grad()
def eval_loss(model, loader, loss_fn, device):
    model.eval()
    total = 0.0
    for X, y in loader:
        X = X.to(device)
        y = y.to(device)
        pred = model(X)
        loss = loss_fn(pred, y)
        total += loss.item() * X.size(0)
    return total / len(loader.dataset)


def main():
    # Если есть расширенный датасет — берём его, иначе старый файл
    csv_path = "watermelon_dataset_extended.csv" if os.path.exists("watermelon_dataset_extended.csv") else "watermelon_dataset.csv"
    df = pd.read_csv(csv_path)

    # --------------------------
    #  TRAIN / TEST — 20% в test
    # --------------------------
    test_df = df.sample(frac=0.2, random_state=42)
    train_df = df.drop(test_df.index).reset_index(drop=True)
    test_df  = test_df.reset_index(drop=True)

    train_ds = WatermelonDS(train_df)
    test_ds  = WatermelonDS(test_df)

    print(f"Dataset size: total={len(df)}, train={len(train_ds)}, test={len(test_ds)}")

    # --------------------------
    #  NORMALIZE INPUTS (z-score) — считаем по TRAIN
    # --------------------------
    mu = train_ds.X.mean(dim=0)
    std = train_ds.X.std(dim=0, unbiased=False)
    std[std < 1e-8] = 1.0  # защита от деления на 0 (напр., embedding = константа)

    # быстрый sanity-check по масштабу (до нормализации)
    print(
        "Input scaling (raw): "
        f"min={train_ds.X.min().item():.1f}, max={train_ds.X.max().item():.1f}"
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = WatermelonNet(mu=mu, std=std).to(device)

    # sanity-check: после встроенной нормализации
    with torch.no_grad():
        x0 = train_ds.X[:128].to(device)
        x0n = (x0 - model.mu) / model.std
        print(
            "Input scaling (after z-score on train): "
            f"min={x0n.min().item():.3f}, max={x0n.max().item():.3f}"
        )

    train_loader = DataLoader(train_ds, batch_size=8, shuffle=True)
    test_loader  = DataLoader(test_ds, batch_size=8, shuffle=False)

    loss_fn = nn.MSELoss()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)

    best = float("inf")
    for epoch in range(1, 201):
        tr = train_one_epoch(model, train_loader, opt, loss_fn, device)
        te = eval_loss(model, test_loader, loss_fn, device)

        if te < best:
            best = te
            torch.save(model.state_dict(), "watermelon_model.pt")

        if epoch % 20 == 0 or epoch == 1:
            print(f"epoch {epoch:03d} | train_loss={tr:.4f} | test_loss={te:.4f} | best={best:.4f}")

    print("✅ Saved ONE model file: watermelon_model.pt (includes mu/std as buffers)")

    # пример загрузки (внутри одного процесса):
    # model2 = WatermelonNet(mu=torch.zeros(36), std=torch.ones(36))
    # model2.load_state_dict(torch.load("watermelon_model.pt", map_location="cpu"))
    # model2.eval()

if __name__ == "__main__":
    main()
