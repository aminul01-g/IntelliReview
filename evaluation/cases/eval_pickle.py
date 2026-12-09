import pickle


def load(blob, expr):
    data = pickle.loads(blob)
    return eval(expr)
