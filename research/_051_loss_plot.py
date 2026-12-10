"""041 실행의 loss.jsonl과 status.json에서 정답 토큰 손실을 읽어 PNG를 만든다.
수업 참고: 03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 셀 23·24의 집계와 선 그래프.
입력 --run은 모델 실행 폴더, --output은 새 PNG 경로다. GPU나 학습 데이터는 열지 않는다.
"""
import argparse
from io import BytesIO
import json
import math
import os
from pathlib import Path


def read_losses(run):
    """동일한 optimizer step 좌표계에 학습 배치와 실제 epoch 끝 검증값을 배치한다."""
    status = json.loads((run / "status.json").read_text(encoding="utf-8"))
    train, validation = [], []
    checked_epochs = set()
    with (run / "loss.jsonl").open(encoding="utf-8") as log:
        for number, line in enumerate(log, 1):
            row = json.loads(line)
            step, epoch, tokens, loss = (row[key] for key in ("step", "epoch", "target_tokens", "loss"))
            if (any(type(n) is not int or n < 1 for n in (step, epoch, tokens))
                    or type(loss) not in (int, float) or not math.isfinite(loss) or loss < 0):
                raise ValueError(f"loss.jsonl {number}행의 step·epoch·토큰 수·손실을 확인하세요.")
            if row["split"] == "train":
                if step != len(train) + 1 or epoch != len(validation) + 1:
                    raise ValueError(f"loss.jsonl {number}행의 학습 순서가 맞지 않습니다.")
                train.append(row)
            elif row["split"] == "validation":
                if not train or (epoch, step) != (train[-1]["epoch"], len(train)) or epoch in checked_epochs:
                    raise ValueError(f"loss.jsonl {number}행이 해당 epoch의 학습 마지막 step과 다릅니다.")
                validation.append(row)
                checked_epochs.add(epoch)
            else:
                raise ValueError(f"loss.jsonl {number}행에서 알 수 없는 split을 발견했습니다.")
    if not train:
        raise ValueError("그릴 수 있는 학습 배치 관측값이 없습니다.")
    if status["state"] == "ready" and (len(train) != status["optimizer_steps"] or train[-1]["epoch"] not in checked_epochs):
        raise ValueError("완료 상태와 손실 로그의 최종 step·검증 횟수가 일치하지 않습니다.")
    return train, validation, status["state"]


def weighted_loss(train):
    """짧은 정답과 긴 정답의 기여를 정답 토큰 수로 가중해 전체 학습 평균을 계산한다."""
    return math.fsum(row["loss"] * row["target_tokens"] for row in train) / sum(row["target_tokens"] for row in train)


def draw_losses(run, output):
    """배치 손실과 전체 평균을 그리고 검증 손실은 측정한 step에만 점을 찍는다."""
    if output.suffix.lower() != ".png":
        raise ValueError("출력 파일에 .png 확장자를 사용하세요.")
    train, validation, state = read_losses(run)
    os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".verification/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    mean = weighted_loss(train)
    steps = [row["step"] for row in train]
    fig, ax = plt.subplots(figsize=(10, 5.4), layout="constrained")
    ax.set_title("Qwen3-1.7B   /   QLoRA training", loc="left", fontsize=17, pad=16)
    ax.set_xlabel("Optimizer step")
    ax.set_ylabel("Cross-entropy loss (nats per target token)")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dce2dc", linewidth=0.7)
    ax.plot(steps, [row["loss"] for row in train], color="#26715a", marker=".", markersize=3,
            linewidth=1, label="Training batch")
    ax.axhline(mean, color="#3d526b", linestyle="--", linewidth=1.4,
               label=f"Training mean, token-weighted ({mean:.4f})")
    if validation:
        ax.scatter([row["step"] for row in validation], [row["loss"] for row in validation],
                   marker="D", s=68, color="#cb5e26", edgecolors="white", linewidths=1, zorder=4,
                   label="Validation, end of epoch")
    ax.legend(loc="upper right", framealpha=0.95)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(bottom=0)
    if len(steps) <= 6:
        ax.set_xticks(steps)
    else:
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
    foot = f"{state}   |   {len(steps)} updates   |   {len(validation)} validation measurements"
    fig.supxlabel(foot, fontsize=9, color="#44564e")
    try:
        image = BytesIO()
        fig.savefig(image, format="png", dpi=155)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as file:
            file.write(image.getbuffer())
    finally:
        plt.close(fig)
    return {"steps": len(train), "train_token_weighted_mean": mean,
            "validation": [{"epoch": r["epoch"], "step": r["step"], "loss": r["loss"]} for r in validation]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(draw_losses(args.run, args.output), ensure_ascii=False))
