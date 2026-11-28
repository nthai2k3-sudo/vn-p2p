"""Dùng Mesa 3.x nếu đã cài; nếu không, dùng lớp thay thế tối thiểu cùng API
(Model(seed), Agent(model), model.random, model.agents.shuffle_do)."""
try:
    from mesa import Agent, Model  # type: ignore
    USING_MESA = True
except ImportError:  # pragma: no cover
    import random
    USING_MESA = False

    class _AgentSet:
        def __init__(self, model):
            self._m = model
            self._items = []

        def __iter__(self):
            return iter(list(self._items))

        def __len__(self):
            return len(self._items)

        def shuffle_do(self, method):
            items = list(self._items)
            self._m.random.shuffle(items)
            for a in items:
                getattr(a, method)()

    class Model:
        def __init__(self, *args, seed=None, **kwargs):
            self.random = random.Random(seed)
            self.agents = _AgentSet(self)

    class Agent:
        def __init__(self, model):
            self.model = model
            self.unique_id = len(model.agents) + 1
            model.agents._items.append(self)
