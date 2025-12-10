# webui/pages.py

import reflex as rx
from .state import State
from .components import (
    navbar,
    md_list_box,
    md_viewer,
    chat_bot,
    navbar_mobile,
    rename_dialog,
    file_move_dialog,
    criteria_dialog,
    delete_confirm_dialog,
)
from . import style

# main 페이지
def index():
    return rx.box(
        rx.html(f"<style>{style.global_code_style}</style>"),
        rename_dialog(),
        file_move_dialog(),
        criteria_dialog(),
        delete_confirm_dialog(),
        rx.desktop_only(
            rx.vstack(
                    #navbar(),
                    rx.hstack(
                        rx.box(
                        md_list_box(),
                        #padding_top='5em',
                        on_click=rx.event.stop_propagation,
                        ),
                    rx.box(
                        md_viewer(),
                        #padding_top='5em',
                        padding_left='5.7em',
                        width='100vw',
                        height='100vh',
                        flex='2',
                    ),
                    rx.box(
                        chat_bot(),
                        #padding_top='5em',
                        height='100%',
                        flex='0.7',
                        # --- ⬇ [신규] 챗봇 너비 고정 ⬇ ---
                        #min_width="0" 
                        # --- ⬆ [신규] ⬆ ---
                    ),
                    width='100vw',
                    height='100vh',
                    on_click=State.collapse_if_expanded(),
                ),
            ),
        ),
        #rx.mobile_and_tablet(navbar_mobile()),
    )