"""FSM states for search UX."""

from aiogram.fsm.state import State, StatesGroup


class SearchStates(StatesGroup):
    """User is expected to enter a music query."""

    waiting_query = State()
