# webui/state.py

import reflex as rx
import os
import asyncio
import json
from typing import Optional, List, Set, Dict, Union
from pathlib import Path
import httpx
from .data_models import DocsResponseData, DocNode, DocNodeWithDepth
from datetime import datetime


class State(rx.State):
    """The app state."""
    
    BASE_URL: str = os.getenv("BACKEND_API_URL", "http://api:8000/api") # reflex 백엔드와 api 컨테이너가 같은 PC에서 작동중일때
    # BASE_URL: str = os.getenv("BACKEND_API_URL", "https://yourdomain.com/api") # reflex 백엔드와 api 컨테이너가 별도의 PC에서 작동중일때

    selected_file_path: Optional[str] = None
    selected_md: bool = False
    is_rename_dialog_open: bool = False
    rename_file_original: str = "" 
    rename_file_new: str = ""
    sidebar_expanded: bool = True

    # --- API 관련 상태 ---
    docs_tree_response: Optional[DocsResponseData] = None
    root_node: Optional[DocNode] = None
    is_loading: bool = False
    error_message: str = ""

    # --- 트리 UI 상태 ---
    open_folder_paths: Set[str] = set()

    # --- 챗봇 상태 ---
    chat_input: str = ""
    chat_history: List[Dict[str, str]] = [ {"role":"assistant","content":"안녕하세요! 내방도의 AI 어시스턴트 도청이입니다. 무엇을 도와드릴까요?"}]
    is_chat_loading: bool = False

    # --- 파일 업데이트 확인 상태 ---
    selected_file_modified_at_str: Optional[str] = None
    is_update_available: bool = False
    _polling_active: bool = False
    _poll_baseline_mod_time: float = 0.0

    # --- 파일 목록 폴링 상태 ---
    _docs_tree_polling_active: bool = False

    # --- 파일 이동 상태 ---
    is_move_dialog_open: bool = False
    move_file_original_path: str = ""
    move_dialog_selected_folder: str = ""
    move_dialog_new_name: str = ""
    move_dialog_open_folders: Set[str] = set()
    
    _md_content_str: str = ""
    _md_cache: Dict[str, str] = {}


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def fetch_docs_tree(self):
        """(백그라운드) 문서 트리 구조를 비동기로 가져옵니다."""
        
        async with self:
            if not self.BASE_URL:
                self.error_message = "BACKEND_API_URL이 설정되지 않았습니다."
                print("환경변수 오류:", self.error_message)
                return
            self.is_loading = True
            self.error_message = ""
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.BASE_URL}/docs_tree", timeout=20) 
                response.raise_for_status()
                json_data = response.json()
            
            async with self:
                self.docs_tree_response = DocsResponseData(**json_data)
                self.root_node = self.docs_tree_response.data 
            
            # 트리 로드 완료 후 전체 파일 프리패치 시작
            return State.start_prefetch_all 
        except httpx.TimeoutException:
            async with self: self.error_message = "API 요청 시간 초과 (20초 초과)."
        except httpx.RequestError as e:
            async with self: self.error_message = f"API 요청 오류: {e}"
        except Exception as e:
            async with self: self.error_message = f"데이터 처리 오류: {e}"
        finally:
            async with self:
                self.is_loading = False
                if self.error_message:
                    print(self.error_message)


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def start_prefetch_all(self):
        """(백그라운드) 모든 마크다운 파일을 미리 가져와 캐시에 저장합니다."""
        files_to_fetch = []
        async with self:
            # 이미 캐시에 있는 파일은 제외하고 가져올 목록 생성
            all_files = self.all_file_paths
            for path in all_files:
                if path not in self._md_cache:
                    files_to_fetch.append(path)
            
            if not files_to_fetch:
                return

            print(f"--- 프리패치 시작: {len(files_to_fetch)}개 파일 ---")

        # 효율성을 위해 하나의 클라이언트 세션 재사용
        async with httpx.AsyncClient() as client:
            for file_path in files_to_fetch:
                # 중간에 페이지를 나갔거나 할 수 있으므로 체크 (선택사항)
                if not self.BASE_URL: 
                    break

                try:
                    url = f"{self.BASE_URL}/file_content/{file_path}"
                    response = await client.get(url, timeout=10)
                    if response.status_code == 200:
                        json_data = response.json()
                        if json_data.get("status") == "success":
                            content = str(json_data.get("data", ""))
                            async with self:
                                self._md_cache[file_path] = content
                except Exception as e:
                    print(f"프리패치 실패 ({file_path}): {e}")
                    # 실패해도 계속 진행
                    continue
        
        print("--- 프리패치 완료 ---")


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def start_docs_tree_poll(self):
        """(백그라운드) 15초 간격으로 문서 트리 구조를 비동기로 가져옵니다 (폴링)."""
        async with self:
            if self._docs_tree_polling_active:
                return
            self._docs_tree_polling_active = True
            print("--- 문서 트리 폴링 시작 ---")

        while True:
            async with self:
                if not self._docs_tree_polling_active:
                    break
                if not self.BASE_URL:
                    print("폴링 중지: BACKEND_API_URL 없음")
                    self._docs_tree_polling_active = False
                    break

            try:
                await asyncio.sleep(15)
            except asyncio.CancelledError:
                async with self:
                    self._docs_tree_polling_active = False
                break

            # 폴링 중인지 다시 확인 (sleep 후)
            async with self:
                if not self._docs_tree_polling_active:
                    break

            try:
                async with httpx.AsyncClient() as client:
                    # 로딩 상태(is_loading)를 건드리지 않고 조용히 가져옴
                    response = await client.get(f"{self.BASE_URL}/docs_tree", timeout=10)
                    response.raise_for_status()
                    json_data = response.json()

                async with self:
                    # 데이터가 유효한 경우에만 업데이트
                    if json_data:
                        new_response = DocsResponseData(**json_data)
                        
                        # 최적화: 데이터가 변경되었을 때만 업데이트 (UI 렌더링 최소화)
                        if self.docs_tree_response != new_response:
                            self.docs_tree_response = new_response
                            self.root_node = self.docs_tree_response.data
            
            except Exception as e:
                # 폴링 중 에러는 사용자에게 팝업을 띄우지 않고 콘솔에만 로그 (일시적 장애 대비)
                print(f"문서 트리 폴링 중 오류 (무시됨): {e}")

    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def expand_sidebar(self): self.sidebar_expanded = True

    @rx.event
    def collapse_if_expanded(self):
        if self.sidebar_expanded: self.sidebar_expanded = False

    @rx.event
    def toggle_sidebar(self): self.sidebar_expanded = not self.sidebar_expanded

    @rx.var
    def is_sidebar_expanded(self) -> bool: return self.sidebar_expanded

    
    @rx.var
    def all_file_paths(self) -> Set[str]:
        if not self.root_node:
            return set()
        
        paths = set()
        queue = [self.root_node]
        while queue:
            node = queue.pop()
            if node.kind == "file":
                paths.add(node.path)
            
            if node.children:
                queue.extend(node.children)
        return paths
    
    
    @rx.event
    def toggle_folder(self, path: str):
        if path in self.open_folder_paths:
            self.open_folder_paths.remove(path)
        else:
            self.open_folder_paths.add(path)
    
    
    def _build_flat_list_recursive(
        self, 
        nodes: List[DocNode], 
        current_depth: int, 
        open_paths: Set[str], 
        flat_list: List[DocNodeWithDepth],
        show_files: bool = True
    ):
        for node in nodes:
            display_name = node.name
            if node.kind == "file":
                if not show_files:
                    continue
                display_name = node.name.removesuffix(".md")
            
            flat_list.append(DocNodeWithDepth(node=node, depth=current_depth, display_name=display_name))
            
            if node.kind == "directory" and node.path in open_paths:
                if node.children:
                    self._build_flat_list_recursive(
                        node.children, 
                        current_depth + 1, 
                        open_paths, 
                        flat_list,
                        show_files
                    )

    
    @rx.var(auto_deps=False, deps={"root_node", "open_folder_paths"})
    def display_nodes(self) -> List[DocNodeWithDepth]:
        if not self.root_node or not self.root_node.children:
            return []
        flat_list: List[DocNodeWithDepth] = []
        self._build_flat_list_recursive(
            self.root_node.children, 
            0, 
            self.open_folder_paths,
            flat_list,
            show_files=True
        )
        return flat_list
    

    @rx.var(auto_deps=False, deps={"root_node", "move_dialog_open_folders"})
    def move_dialog_display_nodes(self) -> List[DocNodeWithDepth]:
        if not self.root_node:
            return []
        flat_list: List[DocNodeWithDepth] = []
        self._build_flat_list_recursive(
            [self.root_node],
            0, 
            self.move_dialog_open_folders,
            flat_list,
            show_files=False
        )
        return flat_list
    
    @rx.event
    def toggle_move_dialog_folder(self, path: str):
        if path in self.move_dialog_open_folders:
            self.move_dialog_open_folders.remove(path)
        else:
            self.move_dialog_open_folders.add(path)

    @rx.event
    def set_move_dialog_selected_folder(self, path: str):
        self.move_dialog_selected_folder = path

    
    def _find_mod_time_in_tree(self, node: Optional[DocNode], path: str) -> Optional[str]:
        if not node:
            return None
        queue = [node]
        while queue:
            current = queue.pop()
            if current.path == path and current.kind == "file":
                return current.modified_at
            if current.children:
                queue.extend(current.children)
        return None

    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def stop_file_update_poll(self):
        """(동기) 폴링 활성화 플래그를 False로 설정합니다."""
        self._polling_active = False

    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def refresh_file_list(self):
        """(동기) 파일 목록 새로고침을 *스케줄링*합니다."""
        
        yield self.stop_file_update_poll()
        yield State.fetch_docs_tree() 
        
        was_update_available = self.is_update_available

        if self.selected_file_path and (self.selected_file_path not in self.all_file_paths):
            yield self.go_to_main()
        
        elif self.selected_file_path:
            new_mod_time = self._find_mod_time_in_tree(self.root_node, self.selected_file_path)
            if new_mod_time:
                self.selected_file_modified_at_str = new_mod_time
            
            self.is_update_available = False
            self._poll_baseline_mod_time = 0.0
                
            yield [
                State.start_file_update_poll(),
                State.fetch_md_content(self.selected_file_path, was_update_available)
            ]


    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def go_to_main(self):
        """(동기) 상태 초기화 후 메인 화면 표시"""
        
        yield self.stop_file_update_poll()
        
        self.selected_file_path = None
        self.selected_md = False
        self.selected_file_modified_at_str = None
        self.is_update_available = False
        self._poll_baseline_mod_time = 0.0
        self._md_content_str = ""


    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def set_selected_file(self, file_path: str, modified_at: str):
        """(동기) 파일 선택 및 비동기 작업 스케줄링"""
        
        yield self.stop_file_update_poll()
        
        self.selected_file_path = file_path
        self.selected_file_modified_at_str = modified_at
        self.selected_md = True
        self.is_update_available = False
        self._poll_baseline_mod_time = 0.0
        self._md_content_str = "# 로딩 중..."
            
        return [
            State.start_file_update_poll(),
            State.fetch_md_content(file_path)
        ]


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True) 
    async def fetch_md_content(self, file_path: str, from_refresh: bool = False):
        """(백그라운드) API에서 파일 내용을 가져와 _md_content_str에 저장합니다."""
        
        async with self:
            if not self.BASE_URL:
                self._md_content_str = "# 오류: BACKEND_API_URL이 설정되지 않았습니다."
                return
            if self.selected_file_path != file_path:
                return

            # 1. 캐시 확인 (새로고침이 아닐 경우)
            if not from_refresh and file_path in self._md_cache:
                self._md_content_str = self._md_cache[file_path]
                return

        try:
            async with httpx.AsyncClient() as client:
                url = f"{self.BASE_URL}/file_content/{file_path}"
                response = await client.get(url, timeout=20)
                response.raise_for_status() 
                json_data = response.json()

            async with self:
                if self.selected_file_path != file_path:
                    return

                if json_data.get("status") == "success":
                    content = str(json_data.get("data", "# 내용 없음"))
                    self._md_content_str = content
                    # 캐시 업데이트
                    self._md_cache[file_path] = content
                    
                    if from_refresh:
                        print(f"--- 최신 파일 수신 완료: {file_path} ---")
                else:
                    self._md_content_str = f"# API 오류: {json_data.get('data', '알 수 없는 오류')}"

        except httpx.TimeoutException:
            async with self: self._md_content_str = "# 오류: API 요청 시간 초과 (20초)"
        except httpx.HTTPStatusError as e:
            async with self: self._md_content_str = f"# 오류: 파일을 불러올 수 없습니다.\n\n(상태 코드: {e.response.status_code})"
        except httpx.RequestError as e:
            async with self: self._md_content_str = f"# 오류: API 요청 중 문제가 발생했습니다.\n\n{str(e)}"
        except Exception as e:
            async with self: self._md_content_str = f"# 오류: 데이터를 처리하는 중 문제가 발생했습니다.\n\n{str(e)}"
    

    @rx.var
    def md_content(self) -> str:
        if self.selected_file_path is None:
            return ""
        return self._md_content_str

    def delete_file(self, file_path: str):
        """(동기) 파일 삭제를 준비하고 비동기 작업을 스케줄링합니다."""
        if file_path == self.selected_file_path:
            yield self.stop_file_update_poll()
        
        return State.task_delete_file(file_path)


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def task_delete_file(self, file_path: str):
        """(백그라운드) 파일을 비동기로 삭제합니다. (내부용)"""
        
        async with self:
            self.is_loading = True
            
            if not self.BASE_URL:
                print(f"파일 삭제 오류: BACKEND_API_URL이 설정되지 않았습니다.")
                self.is_loading = False
                return

        try:
            payload = {
                "file_path": file_path,
                "modified_at": 0,
                "timestamp": datetime.now().isoformat(),
                "ancillary": {}
            }
            
            async with httpx.AsyncClient() as client:
                # DELETE 메서드에 json 인자 사용을 위해 request 사용
                response = await client.request(
                    "DELETE",
                    f"{self.BASE_URL}/delete_file", 
                    json=payload,
                    timeout=20
                )
                response.raise_for_status() 
                json_data = response.json()
            
            if json_data.get("status") == "success":
                print(f"파일 삭제 성공: {json_data.get('data')}")
            else:
                print(f"파일 삭제 API 오류: {json_data.get('data', '알 수 없는 오류')}")

        except Exception as e:
            print(f"파일 삭제 중 오류: {e}")
        finally:
            async with self:
                self.is_loading = False
            # 토스트 알림 추가
            if json_data and json_data.get("status") == "success":
                return [State.refresh_file_list, rx.toast.success(f"파일이 삭제되었습니다: {Path(file_path).name}", close_button=True, position="top-center")]
            else:
                return [State.refresh_file_list, rx.toast.error(f"파일 삭제 실패: {Path(file_path).name}", close_button=True, position="top-center")]


    # --- 삭제 확인 다이얼로그 상태 ---
    is_delete_confirm_open: bool = False
    delete_target_path: str = ""
    delete_target_name: str = ""
    delete_target_type: str = ""  # "file" or "folder"

    @rx.event
    def open_delete_confirm_dialog(self, path: str, type: str):
        self.is_delete_confirm_open = True
        self.delete_target_path = path
        self.delete_target_name = Path(path).name
        self.delete_target_type = type

    @rx.event
    def cancel_delete_confirm(self):
        self.is_delete_confirm_open = False
        self.delete_target_path = ""
        self.delete_target_name = ""
        self.delete_target_type = ""

    @rx.event
    def confirm_delete(self):
        """(동기) 삭제 확인 후 실제 삭제 작업 스케줄링"""
        path = self.delete_target_path
        type = self.delete_target_type
        
        # 다이얼로그 닫기
        events = [State.cancel_delete_confirm()]

        if type == "file":
            # 파일 삭제: 기존 delete_file 로직 활용 (선택된 파일이면 폴링 중지 등)
            if path == self.selected_file_path:
                events.append(State.stop_file_update_poll())
            events.append(State.task_delete_file(path))
        
        elif type == "folder":
            # 폴더 삭제
            events.append(State.task_delete_folder(path))

        return events

    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def task_delete_folder(self, dir_path: str):
        """(백그라운드) 폴더를 비동기로 삭제합니다."""
        async with self:
            self.is_loading = True
            if not self.BASE_URL:
                print(f"폴더 삭제 오류: BACKEND_API_URL이 설정되지 않았습니다.")
                self.is_loading = False
                return

        try:
            payload = {
                "dir_path": dir_path,
                "new_dir_path": "", # 필수 필드라 빈 문자열 전달
                "timestamp": datetime.now().isoformat(),
                "ancillary": {}
            }
            
            async with httpx.AsyncClient() as client:
                # DELETE 메서드에 json 인자 사용을 위해 request 사용
                response = await client.request(
                    "DELETE",
                    f"{self.BASE_URL}/remove_directory", 
                    json=payload,
                    timeout=20
                )
                response.raise_for_status() 
                json_data = response.json()
            
            if json_data.get("status") == "success":
                print(f"폴더 삭제 성공: {json_data.get('data')}")
            else:
                print(f"폴더 삭제 API 오류: {json_data.get('data', '알 수 없는 오류')}")

        except Exception as e:
            print(f"폴더 삭제 중 오류: {e}")
        finally:
            async with self:
                self.is_loading = False
            
            # 토스트 알림 추가
            if json_data and json_data.get("status") == "success":
                return [State.refresh_file_list, rx.toast.success(f"폴더가 삭제되었습니다: {Path(dir_path).name}", close_button=True, position="top-center")]
            else:
                return [State.refresh_file_list, rx.toast.error(f"폴더 삭제 실패: {Path(dir_path).name}", close_button=True, position="top-center")]

    # --- 이름 변경 다이얼로그 상태 ---
    is_rename_dialog_open: bool = False
    rename_file_original: str = ""
    rename_file_new: str = ""

    @rx.event
    def open_rename_dialog(self, file_path: str):
        self.is_rename_dialog_open = True
        self.rename_file_original = file_path
        self.rename_file_new = Path(file_path).name

    @rx.event
    def set_rename_file_new(self, value: str):
        self.rename_file_new = value

    @rx.event
    def cancel_rename(self):
        self.is_rename_dialog_open = False
        self.rename_file_original = ""
        self.rename_file_new = ""

    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def task_move_or_rename_file(self, old_path: str, new_path: str):
        """(백그라운드) 파일 이동/이름변경 API를 비동기로 호출합니다. (내부용)"""
        try:
            async with self:
                self.is_loading = True
            
                if not self.BASE_URL:
                    print("파일 이동/변경 오류: BACKEND_API_URL 없음")
                    raise Exception("BACKEND_API_URL not set")

            payload = {
                "file_path": Path(old_path).as_posix(),
                "dst_file_path": new_path,
                "timestamp": datetime.now().isoformat(),
                "ancillary": {}
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.put(
                    f"{self.BASE_URL}/move_file", 
                    json=payload, 
                    timeout=20
                )
                response.raise_for_status()
                json_data = response.json()

            if json_data.get("status") == "success":
                print(f"파일 이동/변경 성공: {old_path} -> {json_data.get('data')}")
            else:
                print(f"API 오류: {json_data.get('data', '알 수 없는 오류')}")

        except Exception as e:
            print(f"파일 이동/변경 중 오류 발생: {e}")
        
        finally:
            async with self:
                self.is_loading = False
            # 토스트 알림 추가
            if json_data and json_data.get("status") == "success":
                return [State.refresh_file_list, rx.toast.success(f"작업 성공: {Path(old_path).name} -> {Path(new_path).name}", close_button=True, position="top-center")]
            else:
                return [State.refresh_file_list, rx.toast.error(f"작업 실패: {Path(old_path).name}", close_button=True, position="top-center")]

    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def confirm_rename(self):
        """(동기) 이름 변경 확인 및 비동기 작업 스케줄링"""
        try:
            new_name = self.rename_file_new
            if not new_name.endswith(".md"):
                new_name += ".md"
            
            old_path = self.rename_file_original
            new_path_obj = Path(old_path).parent / new_name
            new_path = new_path_obj.as_posix()

            events_to_run = []
            events_to_run.append(State.cancel_rename()) 
            
            if self.selected_file_path == old_path:
                events_to_run.append(State.go_to_main()) 
            
            events_to_run.append(State.task_move_or_rename_file(old_path, new_path)) 
            
            return events_to_run
            
        except Exception as e:
            print(f"confirm_rename 경로 계산 중 오류: {e}")
            self.is_loading = False


    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def open_move_dialog(self, file_path: str):
        if not self.root_node:
            print("오류: Root node가 로드되지 않아 파일 이동 팝업을 열 수 없습니다.")
            return

        self.is_move_dialog_open = True
        self.move_file_original_path = file_path
        
        p = Path(file_path)
        self.move_dialog_selected_folder = str(p.parent.as_posix())
        self.move_dialog_new_name = p.name
        self.move_dialog_open_folders = {str(p.parent.as_posix()), self.root_node.path}

    @rx.event
    def set_move_dialog_new_name(self, new_name: str):
        self.move_dialog_new_name = new_name

    @rx.event
    def cancel_move(self):
        self.is_move_dialog_open = False
        self.move_file_original_path = ""
        self.move_dialog_selected_folder = ""
        self.move_dialog_new_name = ""
        self.move_dialog_open_folders = set()


    # --- ⬇ [조정자: Sync] ⬇ ---
    @rx.event
    def confirm_move(self):
        """(동기) 파일 이동 확인 및 비동기 작업 스케줄링"""
        try:
            old_path = self.move_file_original_path
            new_folder = self.move_dialog_selected_folder
            new_name = self.move_dialog_new_name
            
            if not new_name.endswith(".md"):
                new_name += ".md"

            new_path_obj = Path(new_folder) / new_name
            new_path = new_path_obj.as_posix()
            
            events_to_run = []
            events_to_run.append(State.cancel_move())
            
            if self.selected_file_path == old_path:
                events_to_run.append(State.go_to_main())
            
            events_to_run.append(State.task_move_or_rename_file(old_path, new_path))

            return events_to_run

        except Exception as e:
            print(f"confirm_move 경로 계산 중 오류: {e}")
            self.is_loading = False


    # --- 대화 수집 기준 다이얼로그 상태 ---
    is_criteria_dialog_open: bool = False
    criteria_text: str = ""
    is_criteria_loading: bool = False

    @rx.event
    def open_criteria_dialog(self):
        self.is_criteria_dialog_open = True
        return State.fetch_criteria()

    @rx.event
    def close_criteria_dialog(self):
        self.is_criteria_dialog_open = False

    @rx.event
    def set_criteria_text(self, text: str):
        self.criteria_text = text

    @rx.event
    def apply_preset_criteria(self, preset: str):
        self.criteria_text = preset

    @rx.event(background=True)
    async def fetch_criteria(self):
        """(백그라운드) 대화 수집 기준을 API에서 가져옵니다."""
        async with self:
            self.is_criteria_loading = True
            if not self.BASE_URL:
                print("기준 가져오기 오류: BACKEND_API_URL 없음")
                self.is_criteria_loading = False
                return

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.BASE_URL}/criteria", timeout=10)
                if response.status_code == 200:
                    json_data = response.json()
                    criteria = ""
                    if isinstance(json_data, dict):
                        criteria = json_data.get("data", json_data.get("criteria", ""))
                    
                    async with self:
                        self.criteria_text = criteria
                else:
                    print(f"기준 가져오기 실패: {response.status_code}")

        except Exception as e:
            print(f"기준 가져오기 중 오류: {e}")
        finally:
            async with self:
                self.is_criteria_loading = False

    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def update_criteria(self):
        """(백그라운드) 대화 수집 기준을 API에 저장합니다."""
        async with self:
            if not self.BASE_URL:
                print("기준 저장 오류: BACKEND_API_URL 없음")
                return
            
            text_to_save = self.criteria_text
            self.is_criteria_dialog_open = False

        try:
            # API 요청: { "data": "...", "timestamp": "...", "ancillary": {} }
            payload = {
                "data": text_to_save,
                "timestamp": datetime.now().isoformat(),
                "ancillary": {}
            }
            async with httpx.AsyncClient() as client:
                response = await client.put(
                    f"{self.BASE_URL}/criteria", 
                    json=payload, 
                    timeout=30
                )
                if response.status_code == 200:
                    print("기준 저장 성공")
                    return rx.toast.success("대화 수집 기준이 저장되었습니다.", close_button=True, position="top-center")
                else:
                    print(f"기준 저장 실패: {response.status_code}")
                    return rx.toast.error(f"대화 수집 기준 저장 실패: {response.status_code}", close_button=True, position="top-center")

        except Exception as e:
            print(f"기준 저장 중 오류: {e}")
            return rx.toast.error(f"대화 수집 기준 저장 중 오류가 발생했습니다.", close_button=True, position="top-center")


    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True) 
    async def start_file_update_poll(self):
        """(백그라운드) 10초 간격으로 파일 업데이트를 확인합니다."""
        async with self:
            self._polling_active = True

        while self._polling_active:
            
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                async with self:
                    self._polling_active = False
                break
            
            current_file_path = None
            client_mod_time = 0.0
            is_first_check = False
            BASE_URL = ""
            
            async with self:
                if not self._polling_active:
                    break
                
                if not self.selected_file_path or self.is_update_available:
                    self._polling_active = False
                    break
                
                current_file_path = self.selected_file_path
                is_first_check = self._poll_baseline_mod_time == 0.0

                if is_first_check:
                    try:
                        client_mod_time = float(self.selected_file_modified_at_str)
                    except (ValueError, TypeError, AttributeError):
                        client_mod_time = 0.0
                else:
                    client_mod_time = self._poll_baseline_mod_time

                BASE_URL = self.BASE_URL 
                if not BASE_URL:
                    print("폴링 중지: BACKEND_API_URL 없음")
                    self._polling_active = False
                    break
            
            try:
                payload = {
                    "file_path": current_file_path,
                    "modified_at": client_mod_time,
                    "timestamp": datetime.now().isoformat(),
                    "ancillary": {}
                }
                
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{self.BASE_URL}/is_file_updated", 
                        json=payload, 
                        timeout=15
                    )
                    response.raise_for_status()
                    json_data = response.json()
                
                is_updated = json_data.get("data", False)
                ancillary = json_data.get("ancillary", {})
                server_mod_time = ancillary.get("server_modified_at")

                async with self:
                    if not self._polling_active or self.selected_file_path != current_file_path:
                        break

                    if server_mod_time is not None:
                        self._poll_baseline_mod_time = float(server_mod_time)

                    if is_first_check and is_updated:
                        pass
                    elif not is_first_check and is_updated:
                        print(f"업데이트 발견: {current_file_path}")
                        self.is_update_available = True
                        self._polling_active = False
            
            except httpx.TimeoutException:
                 print(f"폴링 중 타임아웃 발생")
                 async with self: self._polling_active = False
            except httpx.RequestError as e:
                 print(f"폴링 중 API 오류 발생: {e}")
                 async with self: self._polling_active = False
            except Exception as e:
                print(f"폴링 중 알 수 없는 오류 발생: {e}")
                async with self:
                    self._polling_active = False
    
    
    # --- 챗봇 이벤트 핸들러 ---

    @rx.event
    def scroll_to_bottom(self):
        """채팅창 스크롤을 최하단으로 이동"""
        return rx.call_script("document.getElementById('scroll-anchor').scrollIntoView({ behavior: 'smooth' })")

    @rx.event
    def start_new_chat(self):
            self.chat_history = [
                {"role": "assistant", "content": "안녕하세요! 내방도의 AI 어시스턴트 도청이입니다. 무엇을 도와드릴까요?"}
            ]
            self.chat_input = ""
            self.is_chat_loading = False
            return State.scroll_to_bottom()

    @rx.event
    def set_chat_input(self, value: str):
        self.chat_input = value

    @rx.event
    def handle_chat_submit(self):
        """(동기 조정자) 1. 사용자 메시지 추가 -> 2. 비동기 작업 스케줄링"""
        if self.is_chat_loading or not self.chat_input.strip():
            return

        user_message = self.chat_input
        current_history = [dict(m) for m in self.chat_history]
        context_list = []
        if self.selected_file_path:
            context_list.append(f"현재 클라이언트에 표시되고 있는 파일: {self.selected_file_path}")
        
        client_context = "\n".join(context_list)

        self.chat_input = ""
        self.is_chat_loading = True
        self.chat_history.append({"role": "user", "content": user_message})

        return [State.scroll_to_bottom(), State.task_handle_chat_submit(user_message, current_history, client_context)]

    @rx.event
    def add_bot_message(self, bot_response: str, is_error: bool = False):
        """(동기 조정자) 1. 봇 응답 추가 -> 2. 로딩 종료 -> 3. 스크롤 이동"""
        
        content = bot_response
        if is_error:
            content = f"오류: {bot_response}"
            
        self.chat_history.append({"role": "assistant", "content": content})
        self.is_chat_loading = False
        return State.scroll_to_bottom()

    # --- ⬇ [작업자: Async] ⬇ ---
    @rx.event(background=True)
    async def task_handle_chat_submit(self, user_message: str, current_history: List[Dict[str, str]], client_context: Union[str, None]):
        """(백그라운드 작업자) 챗봇 API를 비동기로 호출합니다."""
        
        async with self:
            if not self.BASE_URL:
                return State.add_bot_message("BACKEND_API_URL이 설정되지 않았습니다.", is_error=True)

        try:
            payload = {
                "message": user_message,
                "history": current_history,
                "context": client_context,
                "stream": False
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.BASE_URL}/chat",    
                    json=payload, 
                    timeout=90
                )
                response.raise_for_status()
                json_data = response.json()
            
            bot_response = json_data.get("data", "응답에서 'data'를 찾을 수 없습니다.")
            return State.add_bot_message(bot_response)

        except httpx.TimeoutException:
            return State.add_bot_message("API 요청 시간 초과 (90초)", is_error=True)
        except httpx.RequestError as e:
            return State.add_bot_message(f"API 요청 실패 - {e}", is_error=True)
        except Exception as e:
            return State.add_bot_message(f"알 수 없는 문제 - {e}", is_error=True)