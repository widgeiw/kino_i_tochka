from aiogram.fsm.state import State, StatesGroup

class SearchStates(StatesGroup):
    waiting_for_title = State()


class ReviewStates(StatesGroup):
    waiting_for_rating = State()
    waiting_for_review = State()