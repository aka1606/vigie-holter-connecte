import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app import audit


def test_chaine_intacte(session):
    for i in range(5):
        audit.record(session, "test", details={"i": i})
    session.commit()
    assert audit.verify(session) == {**audit.verify(session), "intact": True, "entries": 5}


def test_modification_bloquee_par_la_base(session):
    audit.record(session, "test")
    session.commit()
    with pytest.raises(DatabaseError):
        session.execute(text("UPDATE audit_log SET event = 'falsifie'"))
    session.rollback()
    with pytest.raises(DatabaseError):
        session.execute(text("DELETE FROM audit_log"))
    session.rollback()


def test_falsification_detectee_meme_sans_trigger(session):
    """Un administrateur de base qui retire le trigger ne peut pas cacher une modification."""
    for i in range(3):
        audit.record(session, "test", details={"i": i})
    session.commit()
    session.execute(text("DROP TRIGGER audit_no_update"))
    session.execute(text("UPDATE audit_log SET details = :d WHERE id = 2"), {"d": '{"i":42}'})
    session.commit()
    result = audit.verify(session)
    assert result["intact"] is False and result["first_broken_id"] == 2
