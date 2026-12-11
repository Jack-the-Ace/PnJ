"""11-D 공감 연구. 091의 한국어·영어 대화에서 다음 공감화자 응답을 학습·검증한다.

[수업 기반] 06 문장 RNN - 다음 문장 예측 셀 3~8과 05 문자 RNN 셀 4~7(첫 셀이 1번).
입력은 답변 직전 경험자 발화, 출력은 응답 토큰과 연구용 집계이며 회원 DB를 읽지 않는다.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
from statistics import median
from time import perf_counter

import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence

from backend._097_companion_reply import companion_reply
from backend._015_intent import analyze


SOURCE = {"ko": "aihub71305", "en": "empatheticdialogues"}
PAD, BEGIN, END, UNKNOWN = range(4)
SEED = 42
MAX_INPUT, MAX_REPLY = 96, 80
BATCH, EPOCHS = 32, 2
# Codex가 작성한 공개 개발 예문이다. 학습/사람 만족도 평가에 사용하지 않는다.
PROBES = {
    "ko": ["피곤하지만 신나게 춤추고 싶어.", "혼자 지내니 외로워요.", "결과를 기다리는데 불안해요.",
           "제 손으로 끝내서 뿌듯해요.", "끝나서 홀가분해요.", "설레는데 동시에 걱정돼요.",
           "친구가 어제 우울했대요.", "전시를 보고 싶어요.", "잘 모르겠어요."],
    "en": ["I'm tired but I want to dance.", "I feel lonely.", "I feel anxious about tomorrow.",
           "I'm proud of myself.", "I feel relieved.", "I'm excited and nervous.",
           "My friend was sad yesterday.", "I want to visit an exhibition.", "I'm not sure."],
}


def select_pairs(path, limits):
    """대화당 첫 감정화자→공감화자 쌍 하나를 뽑는다. 사후 반응과 상황 정답은 입력에 넣지 않는다."""
    pairs = {split: [] for split in limits}
    with path.open(encoding="utf8") as source:
        for line in source:
            row = json.loads(line)
            split = row["split"]
            if split not in pairs:
                continue
            for speaker, listener in zip(row["turns"], row["turns"][1:]):
                if speaker["role"] == "speaker" and listener["role"] == "listener":
                    order = hashlib.sha256(str(row["id"]).encode()).hexdigest()
                    pairs[split].append((order, speaker["text"].strip(), listener["text"].strip()))
                    break
    for split, rows in pairs.items():
        pairs[split] = sorted(rows)[:limits[split]]
        if not pairs[split]:
            raise ValueError(f"{split} 공감 쌍이 없어요.")
    # 091 전처리와 별도로 실제로 쓴 ID·문장 경계를 다시 확인한다.
    seen = set()
    for rows in pairs.values():
        current = {("id", row[0]) for row in rows}
        current.update(("text", " ".join(t.casefold().split())) for _, x, y in rows for t in (x,y))
        if current & seen:
            raise ValueError("서로 다른 구획에서 같은 대화 또는 발화를 발견했어요.")
        seen.update(current)
    return pairs


def charset(rows):
    counts = Counter(char for _, user, reply in rows for char in (user + reply).lower())
    return {c: i + 4 for i, (c, _) in enumerate(counts.most_common(1400))}


def chars(text, vocab, limit):
    return [vocab.get(c, UNKNOWN) for c in text.lower()[:limit]]


def encode_batch(rows, vocab):
    users = [torch.tensor(chars(x,vocab,MAX_INPUT) or [UNKNOWN]) for _,x,_ in rows]
    replies = [torch.tensor([BEGIN, *chars(y,vocab,MAX_REPLY), END]) for _,_,y in rows]
    return (pad_sequence(users,batch_first=True), torch.tensor([len(x) for x in users]),
            pad_sequence(replies,batch_first=True))


class ReplyModel(nn.Module):
    """사용자 발화 마지막 유효 위치의 은닉 상태에서 시작해 공감화자의 다음 글자를 예측한다."""
    def __init__(self, size):
        super().__init__()
        self.embedding = nn.Embedding(size, 32, padding_idx=PAD)
        self.encoder = nn.GRU(32, 64, batch_first=True)
        self.decoder = nn.GRU(32, 64, batch_first=True)
        self.output = nn.Linear(64, size)

    def context(self, users, lengths):
        encoded, _ = self.encoder(self.embedding(users))
        return encoded[torch.arange(len(users)), lengths - 1].unsqueeze(0).contiguous()

    def decode(self, prefix, state):
        output, state = self.decoder(self.embedding(prefix), state)
        return self.output(output), state


def run_batches(model, batches, optimizer=None):
    """공감화자 정답 문자만 loss에 센다. 수업의 한 문장 분류를 조건부 다음 문자 예측으로 바꿨다."""
    model.train(optimizer is not None)
    criterion = nn.CrossEntropyLoss(ignore_index=PAD, reduction="sum")
    total = tokens = 0
    with torch.set_grad_enabled(optimizer is not None):
        for users, lengths, replies in batches:
            logits, _ = model.decode(replies[:, :-1], model.context(users, lengths))
            targets = replies[:, 1:]
            count = int(targets.ne(PAD).sum())
            loss = criterion(logits.transpose(1,2), targets)
            if optimizer is not None:
                optimizer.zero_grad()
                (loss / count).backward()
                optimizer.step()
            total += loss.item()
            tokens += count
    return total / tokens


@torch.inference_mode()
def generate(model, vocab, text):
    """검증 때는 정답을 주지 않고 시작 토큰부터 종료 기호 또는 길이 제한까지 생성한다."""
    reverse = {i: c for c, i in vocab.items()}
    inp = torch.tensor([chars(text, vocab, MAX_INPUT) or [UNKNOWN]])
    state = model.context(inp, torch.tensor([inp.size(1)]))
    token = BEGIN
    result = []
    for _ in range(MAX_REPLY):
        logits, state = model.decode(torch.tensor([[token]]), state)
        logits[0,0,[PAD, BEGIN, UNKNOWN]] = -torch.inf
        token = logits[0,0].argmax().item()
        if token == END:
            break
        result.append(reverse[token])
    return "".join(result).strip()


def experiment(lang, clean, out, cap):
    limits = {"train": cap, "validation": 256}
    if lang == "en":
        limits["test"] = 256
    pairs = select_pairs(clean / (SOURCE[lang] + ".jsonl"), limits)
    vocab = charset(pairs["train"])
    torch.manual_seed(SEED)
    model = ReplyModel(len(vocab) + 4)
    initial = model.output.weight.detach().clone()
    optimizer = torch.optim.Adam(model.parameters(), lr=.003)
    def batches(rows):
        return [encode_batch(rows[i:i+BATCH], vocab) for i in range(0,len(rows),BATCH)]

    train_batches = batches(pairs["train"])
    check = batches(pairs["validation"])
    history = [{"epoch": 0, "train": run_batches(model,train_batches), "validation": run_batches(model,check)}]
    started = perf_counter()
    for epoch in range(1,EPOCHS+1):
        random.Random(SEED + epoch).shuffle(train_batches)
        history.append({"epoch":epoch,"train":run_batches(model,train_batches,optimizer),
                        "validation":run_batches(model,check)})
    elapsed = perf_counter() - started
    delta = (initial - model.output.weight.detach()).abs().max().item()
    if delta == 0:
        raise RuntimeError("출력 가중치가 갱신되지 않았어요.")
    path = out / (lang + ".pt")
    torch.save({"weights": model.state_dict(), "vocab": vocab}, path)
    saved = torch.load(path, map_location="cpu", weights_only=True)
    restored = ReplyModel(len(saved["vocab"])+4)
    restored.load_state_dict(saved["weights"])
    restored.eval()
    checked = PROBES[lang][0]
    if generate(restored, saved["vocab"], checked) != generate(model, vocab, checked):
        raise RuntimeError("저장 전후 생성 문장이 달라요.")
    evaluated = pairs.get("test", pairs["validation"])
    generated, latency = [], []
    same_reply = 0
    for _, text, target in evaluated:
        start = perf_counter()
        response = generate(restored,vocab,text)
        latency.append((perf_counter()-start)*1000)
        generated.append(response)
        same_reply += response.casefold() == target.strip().casefold()
    examples = []
    for text in PROBES[lang]:
        state = analyze(text).state
        examples.append({"input":text, "generated":generate(restored,vocab,text),
                         "rules":{style or "balanced":companion_reply(text,state.emotions,state.desired,style=style)
                                  for style in (None,"T","F")}})
    return {"source":SOURCE[lang], "sizes":{s:len(v) for s,v in pairs.items()},
            "params":sum(v.numel() for v in model.parameters()), "epochs":EPOCHS,"batch":BATCH,
            "learning_rate":.003, "seed":SEED, "max_input_chars":MAX_INPUT,"max_reply_chars":MAX_REPLY,
            "optimizer_updates":len(train_batches)*EPOCHS, "max_output_weight_change":delta,
            "vocab_with_special":len(vocab)+4,"train_validation_seconds":elapsed,"device":"cpu",
            "loss":history,"evaluation_split":"test" if "test" in pairs else "validation",
            "evaluation_loss":run_batches(restored,batches(evaluated)),
            "generation_count":len(evaluated),"exact_reference":same_reply,
            "distinct_generated_responses":len(set(generated)),"empty":generated.count(""),
            "most_repeated_count":Counter(generated).most_common(1)[0][1],
            "median_decode_ms":median(latency),"reload_match":True,"probes":examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--clean",type=Path,default=Path("data/processed/phase11/clean"))
    parser.add_argument("--limit",type=int,default=2048)
    args = parser.parse_args()
    if not 32 <= args.limit <= 20000:
        parser.error("학습 대화 수는 32~20000개로 정해 주세요.")
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    report = {}
    for lang in SOURCE:
        report[lang] = experiment(lang,args.clean,args.output,args.limit)
        (args.output / "metrics.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(lang, report[lang]["optimizer_updates"], report[lang]["loss"],flush=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for (lang, record), ax in zip(report.items(),axes):
        for name in ["train","validation"]:
            ax.plot([p["epoch"] for p in record["loss"]],[p[name] for p in record["loss"]],marker="o",label=name)
        ax.set(title=f"{lang.upper()} · {record['source']}",xlabel="Epoch",ylabel="Character cross-entropy",xticks=[0,1,2])
        ax.legend()
    fig.savefig(args.output/"empathy-loss.png",dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
