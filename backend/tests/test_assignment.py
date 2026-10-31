from app.models import Agent, AssignmentState
from app.services.assignment import assign_next_agent


def test_round_robin_assignment(db_session):
    db_session.add_all(
        [
            Agent(username="agent1", display_name="Agent One", active=True),
            Agent(username="agent2", display_name="Agent Two", active=True),
            AssignmentState(id=1),
        ]
    )
    db_session.commit()
    assert assign_next_agent(db_session) == "agent1"
    db_session.commit()
    assert assign_next_agent(db_session) == "agent2"
    db_session.commit()
    assert assign_next_agent(db_session) == "agent1"
