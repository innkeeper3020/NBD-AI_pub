# webui/components.py

import reflex as rx
from reflex.style import set_color_mode, color_mode
import os
from .state import State
from . import style
from .data_models import DocNode, DocNodeWithDepth

def render_tree_item(item: DocNodeWithDepth) -> rx.Component:
    """
    평탄화된 DocNodeWithDepth 객체를 받아 
    파일/폴더 UI를 렌더링합니다.
    """
    # Pydantic 모델의 속성에 접근
    node = item.node
    depth = item.depth
    display_name = item.display_name
    
    # 들여쓰기 계산 (예: depth * 1.5em)
    indent_style = {"padding_left": f"{depth * 1.5}em"}

    # 1. 파일 렌더링
    file_item = rx.button(
        rx.hstack(
            rx.icon("file-text", size=16, style={"flex_shrink": 0}, color=style.icon_color), 
            rx.text(
                rx.cond(State.is_sidebar_expanded, display_name, ''), 
                **style.md_list_item_text_style
            ),
            rx.menu.root(
                rx.menu.trigger(
                    rx.icon_button(
                        rx.cond(State.is_sidebar_expanded, rx.icon('ellipsis-vertical'), ''),
                        on_click=rx.event.stop_propagation,
                        opacity=rx.cond(State.is_sidebar_expanded, '1', '0'),
                        transform=rx.cond(State.is_sidebar_expanded, 'rotate(180deg)', 'rotate(0deg)'),
                        transition='transform 0.3s ease-in, opacity 0.1s ease-in',
                        **style.md_list_menu_icon_style
                    ),
                ),
                rx.menu.content(
                    rx.menu.item(
                        rx.hstack(rx.icon('file-sliders'), rx.text("파일 이동", size='3')),
                        on_click=[lambda: State.open_move_dialog(node.path), rx.event.stop_propagation],
                        **style.md_list_menu_item_style,
                    ),
                    rx.menu.item(
                        rx.hstack(rx.icon('pencil'), rx.text("이름 변경", size='3')),
                        on_click=[lambda: State.open_rename_dialog(node.path), rx.event.stop_propagation],
                        **style.md_list_menu_item_style
                    ),
                    rx.menu.item(
                        rx.hstack(rx.icon('trash-2'), rx.text("삭제", size='3')),
                        on_click=[lambda: State.open_delete_confirm_dialog(node.path, "file"), rx.event.stop_propagation],
                        **style.md_list_menu_item_style
                    ),
                    **style.md_list_menu_content_style
                ),
            ),
            justify_content='space-between',
            width='100%'
        ),
        on_click=[
            lambda: State.set_selected_file(node.path, node.modified_at), 
            rx.event.stop_propagation
        ], 
        transform=rx.cond(State.is_sidebar_expanded, 'translateX(0px)', 'translateX(-15px)'),
        transition='transform 0.5s ease-out',
        **style.md_list_item_button_style,
        style=indent_style
    )
    
    # 2. 폴더 렌더링
    folder_item = rx.button(
        rx.hstack(
            # 폴더가 열렸는지에 따라 아이콘 변경
            rx.icon(
                rx.cond(
                    State.open_folder_paths.contains(node.path),
                    "folder-open",
                    "folder"
                ),
                size=16, 
                style={"flex_shrink": 0},
                color=style.icon_color
            ),
            rx.text(
                rx.cond(State.is_sidebar_expanded, display_name, ''),
                **style.md_list_item_text_style
            ),
            # 폴더 메뉴 추가
            rx.menu.root(
                rx.menu.trigger(
                    rx.icon_button(
                        rx.cond(State.is_sidebar_expanded, rx.icon('ellipsis-vertical'), ''),
                        on_click=rx.event.stop_propagation,
                        opacity=rx.cond(State.is_sidebar_expanded, '1', '0'),
                        transform=rx.cond(State.is_sidebar_expanded, 'rotate(180deg)', 'rotate(0deg)'),
                        transition='transform 0.3s ease-in, opacity 0.1s ease-in',
                        **style.md_list_menu_icon_style
                    ),
                ),
                rx.menu.content(
                    rx.menu.item(
                        rx.hstack(rx.icon('trash-2'), rx.text("삭제", size='3')),
                        on_click=[lambda: State.open_delete_confirm_dialog(node.path, "folder"), rx.event.stop_propagation],
                        **style.md_list_menu_item_style
                    ),
                    **style.folder_menu_content_style
                ),
            ),
            width="100%",
            justify_content="space-between",
        ),
        on_click=[lambda: State.toggle_folder(node.path), rx.event.stop_propagation],
        transform=rx.cond(State.is_sidebar_expanded, 'translateX(0px)', 'translateX(-15px)'),
        transition='transform 0.5s ease-out',
        **style.md_list_item_button_style,
        style=indent_style
    )

    return rx.cond(
        State.is_sidebar_expanded, # 사이드바가 확장됐을 때만 보여줌
        rx.cond(
            node.kind == "file",
            file_item,
            folder_item
        ),
        '' # 축소됐을 땐 아무것도 안 보여줌
    )

# ⬇⬇⬇ '파일 이동' 팝업용 트리 렌더러 ⬇⬇⬇
def render_move_dialog_tree_item(item: DocNodeWithDepth) -> rx.Component:
    """
    '파일 이동' 팝업창 내부의 폴더 트리를 렌더링합니다.
    (파일은 렌더링하지 않습니다)
    """
    node = item.node
    depth = item.depth
    display_name = item.display_name
    
    # 들여쓰기
    indent_style = {"padding_left": f"{depth * 1.5}em"}
    
    # 현재 아이템이 선택된 폴더인지 확인
    is_selected = (State.move_dialog_selected_folder == node.path)

    # 폴더 렌더링 로직을 변수로 추출
    folder_item = rx.button(
        rx.hstack(
            rx.icon(
                rx.cond(
                    State.move_dialog_open_folders.contains(node.path),
                    "folder-open",
                    "folder"
                ),
                size=16, 
                style={"flex_shrink": 0},
                color=style.icon_color
            ),
            rx.text(
                display_name,
                **style.md_list_item_text_style
            ),
            width="100%",
        ),
        on_click=[
            lambda: State.set_move_dialog_selected_folder(node.path),
            lambda: State.toggle_move_dialog_folder(node.path), 
            rx.event.stop_propagation
        ],
        
        background_color=rx.cond(
            is_selected, 
            style.component_hover_background, # 선택됨
            style.component_background        # 선택 안됨
        ),
        
        **style.move_dialog_tree_item_style,
        style=indent_style
    )

    return rx.cond(
        (node.kind == "file"), # 👈 조건
        rx.fragment(),         # 👈 True일 때 (파일은 무시)
        folder_item            # 👈 False일 때 (폴더는 렌더링)
    )

# 라이트/다크 모드 변환 토글버튼
def dark_mode_toggle() -> rx.Component:
    return rx.segmented_control.root(
        rx.segmented_control.item(
            rx.icon(tag='sun', size=20),
            value='light',
            _hover={'bg': style.component_hover_background}
        ),
        rx.segmented_control.item(
            rx.icon(tag='moon', size=20),
            value='dark',
            _hover={'bg': style.component_hover_background}
        ),
        on_change=set_color_mode,
        **style.dark_mode_toggle_style
    )


# 이름 변경 팝업창
def rename_dialog() -> rx.Component:
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title(
                rx.text("이름 변경"), 
                **style.rename_dialog_title_style
            ),
            rx.alert_dialog.description(
                rx.text("새로운 파일 이름을 입력하세요."),
                color=style.text_color,
            ),
            rx.input(
                value=State.rename_file_new,
                on_change=State.set_rename_file_new,
                placeholder="예: new_file.md",
                **style.rename_dialog_input_style
            ),
            rx.hstack(
                rx.button(
                    "취소",
                    on_click=State.cancel_rename(),
                    color_scheme="ruby",
                    **style.rename_dialog_button_style
                ),
                rx.button(
                    "확인",
                    on_click=State.confirm_rename(),
                    **style.rename_dialog_button_style
                ),
                spacing="3",
                margin_top="1em",
                justify="end",
            ),
            **style.rename_dialog_content_style
        ),
        open=State.is_rename_dialog_open, # 팝업 열림/닫힘 상태
    )

# ⬇⬇⬇ '파일 이동' 팝업창 ⬇⬇⬇
def file_move_dialog() -> rx.Component:
    """[수정] 파일 이동을 위한 팝업창 (폴더 트리 선택 방식)"""
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title(
                rx.text("파일 이동"), 
                **style.rename_dialog_title_style
            ),
            rx.alert_dialog.description(
                rx.text("이동할 폴더를 선택하고 새 파일 이름을 입력하세요."),
                color=style.text_color,
            ),
            
            # --- [신규] 폴더 선택 트리 ---
            rx.text("대상 폴더:", size="2", margin_top="1em", margin_bottom="0.5em"),
            rx.scroll_area(
                rx.vstack(
                    rx.foreach(
                        State.move_dialog_display_nodes, # 👈 팝업 전용 노드 사용
                        render_move_dialog_tree_item   # 👈 팝업 전용 렌더러 사용
                    ),
                    align_items="stretch",
                ),
                type='auto',
                scrollbars='vertical',
                style={
                    "height": "200px", # 스크롤 영역 높이 고정
                    "border": f"1px solid {style.border_color}",
                    "border_radius": "0.5em",
                    "padding": "0.5em"
                }
            ),
            # --- [신규] ---
            
            rx.text(
                "선택된 폴더: ", 
                rx.text(State.move_dialog_selected_folder, font_weight="bold"), 
                size="2", 
                margin_top="0.5em"
            ),

            # --- [수정] 파일 '이름' 입력 ---
            rx.text("새 파일 이름:", size="2", margin_top="1em", margin_bottom="0.5em"),
            rx.input(
                value=State.move_dialog_new_name, # 👈 state var 변경
                on_change=State.set_move_dialog_new_name, # 👈 event 변경
                placeholder="예: new_file.md",
                **style.rename_dialog_input_style
            ),
            # --- [수정] ---

            rx.hstack(
                rx.button(
                    "취소",
                    on_click=State.cancel_move(),
                    color_scheme="ruby",
                    **style.rename_dialog_button_style
                ),
                rx.button(
                    "이동",
                    on_click=State.confirm_move(),
                    **style.rename_dialog_button_style
                ),
                spacing="3",
                margin_top="1em",
                justify="end",
            ),
            **style.rename_dialog_content_style,
            max_width="500px" # 팝업창 크기 조절
        ),
        open=State.is_move_dialog_open,
    )

# ⬇⬇⬇ 삭제 확인 다이얼로그 ⬇⬇⬇
def delete_confirm_dialog() -> rx.Component:
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title(
                rx.text("삭제 확인"),
                **style.rename_dialog_title_style
            ),
            rx.alert_dialog.description(
                rx.cond(
                    State.delete_target_type == "folder",
                    rx.text(f"폴더 '{State.delete_target_name}' 및 내부의 모든 파일을 영구적으로 삭제하시겠습니까?"),
                    rx.text(f"파일 '{State.delete_target_name}'을(를) 영구적으로 삭제하시겠습니까?")
                ),
                color=style.text_color,
            ),
            rx.hstack(
                rx.button(
                    "취소",
                    on_click=State.cancel_delete_confirm(),
                    color_scheme="gray",
                    **style.rename_dialog_button_style
                ),
                rx.button(
                    "삭제",
                    on_click=State.confirm_delete(),
                    color_scheme="ruby",
                    **style.rename_dialog_button_style
                ),
                spacing="3",
                margin_top="1em",
                justify="end",
            ),
            **style.rename_dialog_content_style
        ),
        open=State.is_delete_confirm_open,
    )

# 대화 수집 기준 설정 팝업창
def criteria_dialog() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(
                "대화 수집 기준 설정",
                size="4",
                margin_bottom="1em",
            ),
            rx.dialog.description(
                "AI가 대화를 수집할 때 사용할 최소 판단 기준을 설정합니다.",
                size="2",
                margin_bottom="1em",
                color="gray",
            ),
            
            rx.cond(
                State.is_criteria_loading,
                rx.center(
                    rx.spinner(size="3"),
                    height="200px",
                    width="100%",
                ),
                rx.vstack(
                    rx.text_area(
                        value=State.criteria_text,
                        on_change=State.set_criteria_text,
                        placeholder="기본값 : 정보 가치가 있는 유의미한 대화",
                        height="150px",
                        width="100%",
                        margin_bottom="1em",
                    ),
                    rx.text("프리셋 선택:", size="2", margin_bottom="0.5em"),
                    rx.hstack(
                        rx.button("심도 깊은 학술적 대화", on_click=State.apply_preset_criteria("심도 깊은 학술적 대화"), variant="soft", size="1"),
                        rx.button("일상 대화", on_click=State.apply_preset_criteria("일상 대화"), variant="soft", size="1"),
                        rx.button("업무 미팅", on_click=State.apply_preset_criteria("업무 미팅"), variant="soft", size="1"),
                        spacing="2",
                        margin_bottom="1.5em",
                        flex_wrap="wrap",
                    ),
                    width="100%",
                    align_items="start",
                )
            ),
            
            rx.hstack(
                rx.dialog.close(
                    rx.button("취소", on_click=State.close_criteria_dialog, variant="soft", color_scheme="gray"),
                ),
                rx.dialog.close(
                    rx.button("확인", on_click=State.update_criteria),
                ),
                spacing="3",
                justify="end",
            ),
        ),
        open=State.is_criteria_dialog_open,
        on_open_change=State.close_criteria_dialog,
    )


###############################
##### PC버전 네비게이션 바 #####
###############################
def navbar() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.heading('내방도', size='5', weight='bold', on_click=State.go_to_main(), style={"cursor": "pointer"}),
            align_items='center',
        ),
        dark_mode_toggle(),
        **style.navbar_style
    )


####################################
##### 좌측 마크다운 리스트 박스 #####
####################################
def md_list_box() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.hstack(
                # 제목 텍스트
                rx.text(
                    '내방도',
                    on_click=[State.go_to_main(), State.expand_sidebar()],
                    **style.md_list_title_style
                    ),
                # (새로고침 버튼 제거됨)
                align_items="center",
                justify_content="space-between",
                width="100%",
                padding_right="1em",
            ),
            width="100%",
        ),
        
        # 마크다운 파일 + 폴더 리스트
        rx.scroll_area(
            rx.box(
                rx.vstack(
                    rx.foreach(
                        State.display_nodes,
                        render_tree_item
                    ),
                    padding_top='2em',
                    padding_left='1em',
                    padding_right='1em',
                    opacity=rx.cond(State.is_sidebar_expanded, '1', '0'),
                    transform=rx.cond(State.is_sidebar_expanded, 'translateX(0px)', 'translateX(-15px)'),
                    transition='opacity 0.3s ease-in, transform 0.1s ease-out',
                ),
                overflow='auto',
            ),
            type='auto',
            scrollbars='vertical',
            flex_grow = '1',
            height='0',
            cursor='pointer'
        ),
                rx.box(     # --- 좌측 하단 유틸리티 박스 ---
                    rx.vstack(
                        rx.menu.root(
                            rx.menu.trigger(
                                    rx.icon_button(
                                        rx.icon('bolt'),
                                        **style.md_list_icon_button_style
                                    ),
                            ),
                            rx.menu.content(
                                rx.menu.item(
                                    rx.hstack(rx.icon('message-square-text', color=style.text_color), rx.text('대화 수집 기준', color=style.text_color, size='3')),
                                    border_radius='2em',
                                    _hover={'bg': style.component_hover_background},
                                    on_click=[State.open_criteria_dialog, rx.event.stop_propagation]
                                ),
                                rx.menu.sub(
                                    rx.menu.sub_trigger(    
                                        rx.hstack(rx.icon('sun-moon', color=style.text_color), rx.text('테마', color=style.text_color, size='3')),
                                        border_radius='2em',
                                        _hover={'bg': style.component_hover_background},
                                        on_click=rx.event.stop_propagation,
                                    ),
                                    rx.menu.sub_content(
                                        rx.menu.item(
                                            rx.hstack(rx.icon('sun', color=style.text_color),rx.text('밝게', color=style.text_color, size='3')),
                                            border_radius='2em',
                                            _hover={'bg': style.component_hover_background},
                                            on_click=[set_color_mode('light'), rx.event.stop_propagation]
                                        ),
                                        rx.menu.separator(background_color=style.text_color),
                                        rx.menu.item(
                                            rx.hstack(rx.icon('moon', color=style.text_color), rx.text('어둡게', color=style.text_color, size='3')),
                                            border_radius='2em',
                                            _hover={'bg': style.component_hover_background},
                                            on_click=[set_color_mode('dark'), rx.event.stop_propagation]
                                        ),
                                        background_color=style.component_background,
                                        border_radius='2em',
                                        width='10em',
                                        height='7.2em',
                                        padding='0.5em'
                                    ),
                                ),
                                background_color=style.component_background,
                                border_radius='2em',
                            ),
                        ),
                        rx.tooltip(
                            rx.icon_button(
                                rx.icon('arrow-right'),
                                transform=rx.cond(State.is_sidebar_expanded, 'rotate(-180deg)', 'rotate(0deg)'),
                                transition='transform 0.2s ease-in',
                                on_click=State.toggle_sidebar(),
                                **style.md_list_icon_button_style
                            ),
                            content="사이드바 확장",
                        ),
                    ),
                    **style.md_list_utility_box_style,
                ), 
        width=rx.cond(State.is_sidebar_expanded, '24em', '5.6em'),
        **style.md_list_box_style,
        on_click=rx.cond(State.is_sidebar_expanded, None, State.expand_sidebar()),
        spacing="0"
    )


##############################
##### 중앙 마크다운 뷰어 ######
##############################
def md_viewer() -> rx.Component:
    return rx.box(
        # --- [NEW] Refresh Button (우측 상단) ---
        rx.box(
            rx.tooltip(
                rx.icon_button(
                    rx.icon("rotate-cw", size=21),
                    on_click=State.refresh_file_list(),
                    disabled=rx.cond(State.is_update_available, False, True),
                    color=rx.color_mode_cond(light="#1a1a1d", dark="#ffffff"),
                    variant="ghost",
                    border_radius="1.5em",
                    _hover={"cursor": "pointer", "bg": style.component_hover_background},
                    _disabled={
                        "color": "gray",
                        "cursor": "not-allowed",
                    },
                ),
                content=rx.cond(
                    State.is_update_available,
                    "새 버전이 있습니다! (클릭하여 새로고침)",
                    "최신 버전입니다"
                ),
                open=State.is_update_available,  # 파일 갱신 가능하면 툴팁 표시
            ),
            position="absolute",
            top="2em",
            right="2em",
            z_index="10",
        ),
        # ---------------------------------------

        rx.cond(
            State.selected_md,
            # True일 때 (파일 선택됨)
            rx.cond(
                State.md_content == "# 로딩 중...",
                # [신규] 로딩 중일 때: 중앙 스피너 표시
                rx.vstack(
                    rx.spinner(size="3"),
                    rx.text(
                        "로딩 중...", 
                        size="5", 
                        margin_top="1em",
                        **style.md_viewer_fallback_text_style
                    ),
                    align_items='center',
                    justify_content='center',
                    height="100%",
                ),
                # [기존] 로딩 완료 시: 마크다운 표시
                rx.scroll_area(
                    rx.markdown(
                        State.md_content,
                        **style.md_viewer_markdown_style
                    ),
                    type="auto",
                    scrollbars="vertical",
                    style={"height": "100%"}
                )
            ),
            # False일 때 (파일 선택 안 됨)
            rx.vstack(
                rx.text('내방도에 오신 것을 환영합니다.', font_size='2em', **style.md_viewer_fallback_text_style),
                rx.text('좌측의 Markdown파일을 선택해주세요.', font_size='1.5em', **style.md_viewer_fallback_text_style),
                align_items='center',
                justify_content='center',
                height="100%",
            ),
        ),
        position="relative",
        **style.md_viewer_style
    )


################
##### 챗봇 #####
################
def chat_bot() -> rx.Component:
    """임시 챗봇 UI 컴포넌트"""
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.text('AI Assistant'),
                rx.tooltip(
                    rx.icon_button(
                        rx.icon("square-pen", size=20),
                        on_click=State.start_new_chat(),
                        is_disabled=State.is_chat_loading,
                        variant="ghost",
                        color=style.text_color,
                        border_radius="1.5em",
                        _hover={"bg": style.component_hover_background, "cursor": "pointer"},
                    ),
                    content="새 대화 시작",
                ),
                **style.chat_bot_header_style,
            ),
            
            rx.scroll_area(
                rx.vstack(
                    rx.foreach(
                        State.chat_history,
                        lambda message: rx.cond(
                            message["role"] == "user",
                            rx.box(
                                rx.markdown(message["content"]),
                                style=style.user_message_style
                            ),
                            rx.box(
                                rx.markdown(message["content"]),
                                style=style.bot_message_style
                            )
                        )
                    ),
                    
                    rx.cond(
                        State.is_chat_loading,
                        rx.box(
                            rx.spinner(size="2"),
                            style=style.bot_message_style,
                            padding_x="1.5em",
                            padding_y="0.8em",
                        )
                    ),

                    # [NEW] 스크롤 앵커 (이 요소가 보이도록 스크롤됨)
                    rx.box(id="scroll-anchor"),

                    spacing="3",
                    width="100%",
                    padding_x="0.5em"
                ),
                id="chat-scroll-area",
                type="auto",
                scrollbars="vertical",
                flex="1",
                height="0",
            ),
            
            rx.hstack(
                rx.input(
                    value=State.chat_input,
                    on_change=State.set_chat_input,
                    on_key_down=lambda e: rx.cond(
                        e == "Enter",
                        State.handle_chat_submit(),
                        None
                    ),
                    placeholder="메시지를 입력하세요...",
                    **style.chat_input_style
                ),
                rx.tooltip(
                    rx.icon_button(
                        rx.cond(
                            State.is_chat_loading,
                            rx.spinner(size="3"),
                            rx.icon(tag="send")
                        ),
                        on_click=State.handle_chat_submit(),
                        is_disabled=State.is_chat_loading,
                        **style.chat_send_button_style
                    ),
                    content="입력",
                ),
                width="100%",
                spacing="3",
                align_items="center",
            ),
            
            height="100%",
            width="100%",
            padding="1em",
            spacing="4"
        ),
        **style.chat_bot_style
    )


# 모바일 버전 네비게이션 바
def navbar_mobile() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.heading('내방도', size='7', weight='bold', on_click=State.go_to_main(), style={"cursor": "pointer"}),
            align_items="center",
        ),
        rx.menu.root(
            rx.menu.trigger(
                rx.icon('menu', size=30)
            ),
            rx.menu.content(
                rx.menu.item(rx.link(rx.text('테스트1'), href='#')),
                rx.menu.item(rx.link(rx.text('테스트2'), href='#')),
                rx.menu.item(rx.link(rx.text('테스트3'), href='#')),
                rx.menu.item(rx.link(rx.text('테스트4'), href='#')),
            ),
        ),
        justify='between',
        align_items='center',
        width='100%',
        bg=rx.color('accent', 3),
        padding='1em',
        position='fixed',
    )