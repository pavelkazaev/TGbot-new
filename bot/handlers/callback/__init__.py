from .styles_menu import router as styles_menu
from .manual import router as manual
from .gender_for_model import router as gender_for_model
from .buy_generation import router as buy_generation
from .create_payment import router as create_payment
from .choose_model import router as choose_model
from .add_new_model import router as add_new_model
from .random_creation import router as random_creation
from .broadcast_btn import router as broadcast_btn
from .payment_choice import router as payment_choice
from .settings import router as settings

__all__ = [
    'styles_menu', 'manual', 'gender_for_model', 'buy_generation',
    'create_payment', 'choose_model', 'add_new_model', 'random_creation',
    'broadcast_btn', 'payment_choice', 'settings'
] 