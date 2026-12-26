"""Genie session broker: complete() is the billing stop."""
from resileos.studio.world.genie.session_broker import GenieSessionBroker, RelayPolicy


class _Token:
    pass


class _Interaction:
    def __init__(self, iid):
        self.id = iid


class _Session:
    def __init__(self):
        self.stream_url = "studio://genie/stream"
        self.closed = False

    def send(self, _msg):
        return None


class FakeSDK:
    def __init__(self):
        self.completed = []
        self._n = 0
        self.auth_tokens = self
        self.interactions = self

    def create(self, **kwargs):
        if "input" in kwargs or "response_modalities" in kwargs:
            self._n += 1
            return _Interaction(f"ix-{self._n}")
        return {"token": "ephemeral", "uses": 1}

    def connect(self, interaction, token, transport="webrtc"):
        return _Session()

    def complete(self, session):
        self.completed.append(session)


def test_happy_path_completes():
    sdk = FakeSDK()
    broker = GenieSessionBroker(sdk=sdk, relay_policy=RelayPolicy(enabled=False))
    with broker.session_context(prompt="a quiet harbor") as rec:
        assert rec["completed"] is False
        assert broker.active_count() == 1
        assert rec["interaction_id"] in broker._live
    assert rec["completed"] is True
    assert broker.active_count() == 0
    assert len(sdk.completed) == 1


def test_exception_path_completes():
    sdk = FakeSDK()
    broker = GenieSessionBroker(sdk=sdk)
    rec = None
    try:
        with broker.session_context(prompt="a quiet harbor") as rec:
            raise RuntimeError("stream dropped")
    except RuntimeError:
        pass
    assert rec is not None
    assert rec["completed"] is True
    assert broker.active_count() == 0
    assert len(sdk.completed) == 1


def test_double_complete_is_idempotent():
    sdk = FakeSDK()
    broker = GenieSessionBroker(sdk=sdk)
    rec = broker.create_session(prompt="a quiet harbor")
    broker.complete(rec)
    broker.complete(rec)
    assert rec["completed"] is True
    assert len(sdk.completed) == 1
    assert broker.active_count() == 0


def test_live_records_are_keyed_on_interaction_id():
    sdk = FakeSDK()
    broker = GenieSessionBroker(sdk=sdk)
    rec = broker.create_session(prompt="a quiet harbor")
    assert isinstance(broker._live, dict)
    assert broker._live[rec["interaction_id"]] is rec
    broker.complete(rec)
