"""A fixed feature map lets a trained linear classifier learn new plant terms."""

from collections.abc import Sequence
from copy import deepcopy

import numpy as np
from langchain_core.runnables import RunnableLambda
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import SGDClassifier

from .corpus import QUEUES, Order

FEATURES = HashingVectorizer(n_features=2**15, alternate_sign=False, ngram_range=(1, 2))
SOURCE_EPOCHS = 15
ADAPT_EPOCHS = 6


def fit(rows: Sequence[Order], *, initial: SGDClassifier | None = None) -> SGDClassifier:
    if initial is None:
        model = SGDClassifier(
            loss="log_loss",
            fit_intercept=False,
            learning_rate="constant",
            eta0=0.5,
            alpha=0.0001,
            shuffle=False,
            random_state=17,
        )
        epochs = SOURCE_EPOCHS
    else:
        model = deepcopy(initial)
        epochs = ADAPT_EPOCHS
    matrix = FEATURES.transform([row.note for row in rows])
    labels = np.array([row.queue for row in rows])
    rng = np.random.default_rng(17)
    for _ in range(epochs):
        order = rng.permutation(len(rows))
        model.partial_fit(matrix[order], labels[order], classes=QUEUES)
    return model


def predictor(model: SGDClassifier):
    def classify(matrix) -> str:
        scores = model.decision_function(matrix)[0]
        runner_up, best = np.argsort(scores)[-2:]
        if scores[best] - scores[runner_up] < 0.05:
            return "review"
        return str(model.classes_[best])

    return RunnableLambda(lambda note: FEATURES.transform([note])) | RunnableLambda(classify)


def evaluate(rows: Sequence[Order], predict) -> dict:
    actual = predict.batch([row.note for row in rows], config={"max_concurrency": 1})
    cases = [
        {"id": row.id, "expected": row.queue, "predicted": label}
        for row, label in zip(rows, actual, strict=True)
    ]
    recalls = {}
    for queue in QUEUES:
        group = [case for case in cases if case["expected"] == queue]
        recalls[queue] = sum(case["predicted"] == queue for case in group) / len(group)
    return {
        "balanced_accuracy": sum(recalls.values()) / len(recalls),
        "recall": recalls,
        "cases": cases,
    }
