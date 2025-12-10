# webui/style.py
import reflex as rx
from reflex.style import color_mode

# --- 🎨 색상 팔레트 및 동적 스타일 ---

# 메인 텍스트 색상
text_color = rx.color_mode_cond(light="#1a1a1d", dark="#e0e0e0")

# 사이드바 아이콘 색상
icon_color = rx.color_mode_cond(light="#1a1a1d", dark="#e0e0e0")

# 앱 전체 배경색 (md_viewer의 배경)
app_background = rx.color_mode_cond(light="#f2f2f7", dark="#1a1a1d")

# 컴포넌트 배경색 (사이드바, 챗봇, 다이얼로그 등)
component_background = rx.color_mode_cond(light="#ffffff", dark="#252830")

# 컴포넌트 호버(hover) 배경색
component_hover_background = rx.color_mode_cond(light="#D1D1D6", dark="#2C3D53")

# 테두리 색상
border_color = rx.color_mode_cond(light="rgba(0,0,0,0.1)", dark="rgba(255,255,255,0.08)")

# --- 챗봇 전용 색상 ---
chat_text_color = "#000000"
bot_chat_gradient = "linear-gradient(135deg, #b2f7fd, #b7c1ec, #d089e2)"
user_chat_bg = "#70eeb1"
send_button_gradient = "linear-gradient(135deg, #644bb1, #a67998, #df9f82)"


# --- 🔧 기본 스타일 ---

app_style = {
    "font_family": "inherit",
    "background": app_background,
    "color": text_color,
    "transition": "background 0.3s ease, color 0.3s ease",
}


# --- 🧩 컴포넌트별 스타일 ---

dark_mode_toggle_style = {
    "variant": "classic",
    "radius": "large",
    "_hover": {"bg": component_hover_background},
    "value": color_mode, 
}

rename_dialog_content_style = {
    "background_color": component_background,
    "border_radius": "2em",
}

rename_dialog_title_style = {
    "color": text_color,
}

rename_dialog_input_style = {
    "margin_top": "1em",
    "border_radius": "2em",
}

rename_dialog_button_style = {
    "border_radius": "2em",
    "variant": "solid",
}

navbar_style = {
    "justify": "between",
    "align_items": "center",
    "width": "100%",
    "bg": component_background,
    "padding": "1em",
    "position": "fixed",
    "border": f"1px solid {border_color}",
    "border_radius": "1em",
    "z_index": "100",
    "transition": "background 0.3s ease",
}

md_list_box_style = {
    "background_color": component_background,
    "height": "100vh",
    "border_top_right_radius": "2em",
    "border_bottom_right_radius": "2em",
    "padding_top": "1em",
    "position": "fixed",
    "left": "0",
    "shadow": "lg",
    "border": f"1px solid {border_color}",
    "z_index": "999",
    "overflow": "hidden",
    "transition": (
        "width 0.27s cubic-bezier(0.32, 0, 0.28, 1), "
        "background 0.27s cubic-bezier(0.32, 0, 0.28, 1)"
    ),
}

md_list_title_style = {
    "font_size": "1.2em",
    "font_weight": "bold",
    "cursor": "pointer",
    "padding_left": "0.8em",
    'padding_top': '0.5em',
    "color": rx.color_mode_cond(light="#1a1a1d", dark="#ffffff"), 
    "height": "2.8em",
    "white_space": "nowrap",
}

base_tree_item_style = {
    "margin_y": "0.3em",
    "border_radius": "1.5em",
    "_hover": {"bg": component_hover_background},
    "cursor": "pointer",
    "width": "100%",
    "height": "3.2em",
    "text_align": "left",
}

md_list_item_button_style = {
    **base_tree_item_style,
    "background_color": component_background,
}

move_dialog_tree_item_style = {
    **base_tree_item_style,
}

# --- ⬇ [수정됨] 텍스트 오버플로우 해결 스타일 ⬇ ---
md_list_item_text_style = {
    "color": text_color,
    "text_align": "left",
    
    # 1. 남은 공간을 모두 차지하도록 함
    "flex": "1",       
    
    # 2. [핵심] 너비를 0으로 시작하게 하여, 컨텐츠가 길어도 
    #    부모(버튼)를 강제로 늘리지 않고 자신의 영역 내에서 줄어들게 함
    "width": "0", 
    
    "style": {
        "whiteSpace": "nowrap",
        "overflow": "hidden",
        "textOverflow": "ellipsis",
    },
}
# --- ⬆ [수정됨] ⬆ ---

md_list_menu_icon_style = {
    "border_radius": "1.5em",
    "variant": "ghost",
    "color": text_color,
    "_hover": {"cursor": "pointer"},
}

md_list_menu_content_style = {
    "background_color": component_background,
    "width": "11em",
    "height": "9.4em",
    "border_radius": "2em",
    "padding": "0.5em",
}

folder_menu_content_style = {
    "background_color": component_background,
    "width": "11em",
    "height": "4.5em",
    "border_radius": "2em",
    "padding": "0.5em",
}

md_list_menu_item_style = {
    "color": text_color,
    "height": "2.8em",
    "border_radius": "2em",
    "_hover": {"bg": component_hover_background, "cursor": "pointer"},
}

md_list_utility_box_style = {
    "padding_left": "1.5em",
    "shadow": "lg",
    "color": text_color,
    "overflow": "hidden",
    "height": "8em",
    "padding_bottom": "2em",
    "display": "flex",
    "justify_content": "start",
    "align_items": "center",
}

md_list_icon_button_style = {
    "border_radius": "1.5em",
    "size": "3",
    "background_color": component_background,
    "_hover": {"bg": component_hover_background},
    "color": text_color,
    "cursor": "pointer",
}

md_viewer_style = {
    "background_color": app_background,
    "height": "100%",
    "border": f"1px solid {border_color}",
}

md_viewer_markdown_style = {
    "padding": "3.5em",
    "color": text_color,
}

md_viewer_fallback_text_style = {
    "font_weight": "bold",
    "color": text_color,
}

chat_bot_style = {
    "background_color": component_background,
    "height": "100%",
    "border_top_left_radius": "2em",
    "border_bottom_left_radius": "2em",
    "border": f"1px solid {border_color}",
}

chat_bot_header_style = {
    "color": text_color,
    "font_size": "1.5em",
    "font_weight": "bold",
    "border_top_left_radius": "2em",
    "align_items": "center",
    "justify_content": "space-between",
    "width": "100%",
    "height": "2em",
}

bot_message_style = {
    "bg": bot_chat_gradient,
    "padding": "0.5em 1em",
    "border_radius": "2em 2em 2em 0",
    "align_self": "flex-start",
    "color": chat_text_color,
    "max_width": "100%",
    "overflow_wrap": "break-word",
}

user_message_style = {
    "bg": user_chat_bg,
    "padding": "0.5em 1em",
    "border_radius": "2em 2em 0 2em",
    "align_self": "flex-end",
    "color": chat_text_color,
    "max_width": "100%",
    "overflow_wrap": "break-word",
}

chat_input_style = {
    "border_radius": "2em",
    "height": "4em",
    "flex": "1",
}

chat_send_button_style = {
    "height": "3em",
    "width": "3em",
    "border_radius": "2em",
    "style": {"background": send_button_gradient},
    "_hover": {"cursor": "pointer", "scale": "1.1"},
}


####################### glassmorphism ###########################

whole_background_glass_style = {
            "background": "linear-gradient(135deg, #cd8ae2, #b9c0f2, #b0f5fd)",
        }

chat_background_glass_style = {
            'background': "linear-gradient(135deg, #cd8ae2, #b9c0f2, #b0f5fd)",
            "height": "100%",
            "border_top_left_radius": "2em",
            "border_bottom_left_radius": "2em",
            }


bot_message_glass_style = {
    "background": "linear-gradient(135deg, rgba(37,40,48,0.25), rgba(163,191,250,0.18))",
    "backdrop-filter": "blur(18px)",
    "border": "1px solid rgba(255,255,255,0.25)",
    "box-shadow": "0 4px 24px rgba(0,0,0,0.19)",
    "padding": "0.5em 1em",
    "border_radius": "2em 2em 2em 0",
    "align_self": "flex-start",
}

# 전역 CSS 스타일: rt-Code code 태그 색상 검은색으로 고정
global_code_style = "code.rt-reset.rt-Code.rt-variant-soft { color: #000000 !important; }"