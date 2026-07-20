"""Built-in strategies.

Importing this package registers every built-in strategy into the default
registry (via the ``@register_strategy`` decorator on each class). Custom
strategies can be added the same way without modifying MirrorMind source.
"""

from __future__ import annotations

from .base import BaseStrategy
from .button import ButtonStrategy
from .calendar import CalendarStrategy
from .checkbox import CheckboxStrategy
from .drawer import DrawerStrategy
from .dropdown import DropdownStrategy
from .image import ImageStrategy
from .keyboard import KeyboardStrategy
from .link import LinkStrategy
from .login import LoginStrategy
from .modal import ModalStrategy
from .navigation import NavigationStrategy
from .pagination import PaginationStrategy
from .radio import RadioStrategy
from .search import SearchStrategy
from .table import TableStrategy
from .text_input import TextInputStrategy
from .textarea import TextareaStrategy
from .tooltip import TooltipStrategy
from .upload import UploadStrategy

BUILTIN_STRATEGIES: tuple[type[BaseStrategy], ...] = (
    TextInputStrategy,
    TextareaStrategy,
    SearchStrategy,
    LoginStrategy,
    DropdownStrategy,
    CheckboxStrategy,
    RadioStrategy,
    ButtonStrategy,
    LinkStrategy,
    ModalStrategy,
    DrawerStrategy,
    TooltipStrategy,
    TableStrategy,
    PaginationStrategy,
    UploadStrategy,
    ImageStrategy,
    CalendarStrategy,
    NavigationStrategy,
    KeyboardStrategy,
)

__all__ = [
    "BUILTIN_STRATEGIES",
    "BaseStrategy",
    "ButtonStrategy",
    "CalendarStrategy",
    "CheckboxStrategy",
    "DrawerStrategy",
    "DropdownStrategy",
    "ImageStrategy",
    "KeyboardStrategy",
    "LinkStrategy",
    "LoginStrategy",
    "ModalStrategy",
    "NavigationStrategy",
    "PaginationStrategy",
    "RadioStrategy",
    "SearchStrategy",
    "TableStrategy",
    "TextInputStrategy",
    "TextareaStrategy",
    "TooltipStrategy",
    "UploadStrategy",
]
