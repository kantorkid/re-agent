from src.sessions import MemorySessionStore

def test_new_session_starts_empty():
    store = MemorySessionStore()
    assert store.get(store.create()) == []

def test_unknown_session_is_none():
    assert MemorySessionStore().get("made-up") is None

def test_saved_history_round_trips():
    store = MemorySessionStore()
    sid = store.create()
    store.save(sid, [{"role": "user", "content": "hi"}])
    assert store.get(sid) == [{"role": "user", "content": "hi"}]

def test_changes_without_save_are_lost():
    store = MemorySessionStore()
    sid = store.create()
    store.get(sid).append({"role": "user", "content": "unsaved"})
    assert store.get(sid) == []

def test_session_ids_are_unique_and_long():
    store = MemorySessionStore()
    a, b = store.create(), store.create()
    assert a != b and len(a) >= 32