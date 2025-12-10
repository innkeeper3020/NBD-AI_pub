# project.py

import reflex as rx
from rxconfig import config
from .webui.pages import index
from .webui import style
import os
from dotenv import load_dotenv
from .webui.state import State


load_dotenv()


# def index():
#     return rx.box(
#         rx.text('주소에 /main 추가')
#     )

app = rx.App()
app.add_page(index, title='내방도', on_load=[State.fetch_docs_tree(), State.start_docs_tree_poll()])


# --- ⬇ 테스트용 사용안함 ⬇ ---
#app.add_page(main, title='내방도', on_load=State.fetch_docs_tree())
