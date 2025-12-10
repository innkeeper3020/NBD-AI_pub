import os
import redis
import time
import json
from typing import List, Optional, Dict

class RedisManager:
    _instance = None
    
    # Redis Key 상수
    _KEY_CRITERIA = "criteria"
    _KEY_DIALOG_QUEUE = "dialog_queue"
    _KEY_CONTEXT = "document_generator:context"  # 주제 맥락 저장 키
    
    # 재접속 설정
    _MAX_RETRIES = 5 # 재접속 시도 횟수
    _RETRY_DELAY = 2 # 재접속 시도 후 대기 시간

    # 동일한 대화 입력 반복 방지 설정
    _PUSH_SAME_DIALOG_PATIENCE = 5

    def __new__(cls):
        if not cls._instance:
            cls._instance = super(RedisManager, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        self.redis_host = os.getenv("REDIS_HOST", "redis")
        self.redis_port = int(os.getenv("REDIS_PORT", 6379))
        self.r = None
        # 동일한 대화 입력 반복 방지용 인스턴스 변수
        self._same_dialog_count = 0
        self._latest_submitted_dialog = None
        self._connect()

    def _connect(self):
        try:
            self.r = redis.Redis(
                host=self.redis_host, 
                port=self.redis_port, 
                db=1, 
                decode_responses=True,
                socket_connect_timeout=2
            )
            self.r.ping()
            print(f"[RedisManager] Redis DB 연결 완료 {self.redis_host}:{self.redis_port}")
        except redis.ConnectionError as e:
            print(f"[RedisManager] Redis DB 연결 실패 {e}")

    def _execute_with_retry(self, func, *args, **kwargs):
        """자동 재접속 로직"""
        retries = 0
        while retries < self._MAX_RETRIES:
            try:
                if self.r is None:
                    self._connect()
                return func(*args, **kwargs)
            except (redis.ConnectionError, redis.TimeoutError):
                retries += 1
                print(f"[RedisManager] 연결 실패, 재시도 중 ({retries}/{self._MAX_RETRIES})...")
                time.sleep(self._RETRY_DELAY)
                self._connect()
            except Exception as e:
                print(f"[RedisManager] {func.__name__} 실행중 예상치 못한 오류: {e}")
                raise e
        print("[RedisManager] 5번 재시도 했지만 Redis DB 연결에 실패 했습니다.")
        return None

    # 1. Criteria (판단 기준) 
    @property
    def criteria(self) -> str:
        """
        [GET] manager.criteria 로 값을 읽을 때 실행된다.
        """
        value = self.r.get(self._KEY_CRITERIA)
        if not value:
            return "정보 가치가 있는 유의미한 대화" # 기본값
        return value

    @criteria.setter
    def criteria(self, new_value: str):
        """
        [SET] manager.criteria = "새 값" 으로 값을 넣을 때 실행된다.
        """
        self.r.set(self._KEY_CRITERIA, new_value)
        print(f"[RedisManager] Criteria updated to: {new_value}")

    # 2. Dialog (대화 목록)
    def push_dialog(self, dialog: str, top_priority: bool = False):
        """
        큐에 dialog를 push합니다.
        top_priority: True일 경우 가장 우선순위가 높은 대화로 push합니다.
        """
        # 동일한 dialog가 연속으로 들어오는지 확인
        if self._latest_submitted_dialog == dialog:
            self._same_dialog_count += 1
            if self._same_dialog_count >= self._PUSH_SAME_DIALOG_PATIENCE:
                print(f"[RedisManager] 동일한 dialog가 {self._PUSH_SAME_DIALOG_PATIENCE}번 이상 연속 입력되었습니다. 이 dialog는 무시됩니다: {dialog}")
                return
        else:
            # 다른 dialog가 들어오면 카운트 리셋
            self._same_dialog_count = 0
        
        # push 실행
        result = self._execute_with_retry(self.r.lpush if top_priority else self.r.rpush, self._KEY_DIALOG_QUEUE, dialog)
        
        # push 성공 후에만 상태 업데이트 (실패 시 None 반환)
        if result is not None:
            self._latest_submitted_dialog = dialog

    @property
    def dialog(self) -> str:
        """
        [GET] 큐에 쌓인 dialog를 pop합니다.
        반환값: dialog 문자열
        """
        result = self._execute_with_retry(self.r.lpop, self._KEY_DIALOG_QUEUE)
        return result
    
    @dialog.setter
    def dialog(self, dialog: str):
        """
        dialog를 큐에 추가합니다.
        """
        self.push_dialog(dialog)

    # 3. Context (주제 맥락) - Document Generator용
    def save_context(self, subject: str, category: Optional[str] = None, 
                     docs_name: Optional[str] = None, dialog: Optional[str] = None) -> bool:
        """
        주제 맥락을 Redis에 저장합니다.
        
        Args:
            subject: 주제
            category: 카테고리 (없으면 None)
            docs_name: 문서명 (없으면 None)
            dialog: 이전 대화록 (없으면 None)
            
        Returns:
            저장 성공 여부
        """
        context = {
            "subject": subject,
            "category": category,
            "docs_name": docs_name,
            "dialog": dialog,  # 이전 대화록 추가
            "timestamp": time.time()
        }
        try:
            result = self._execute_with_retry(
                self.r.set, 
                self._KEY_CONTEXT, 
                json.dumps(context, ensure_ascii=False)
            )
            if result:
                print(f"[RedisManager] 맥락 저장 완료: {subject}")
            return result is not None
        except Exception as e:
            print(f"[RedisManager] 맥락 저장 실패: {e}")
            return False

    def load_context(self) -> Optional[Dict]:
        """
        저장된 주제 맥락을 로드합니다.
        
        Returns:
            맥락 딕셔너리 (없으면 None)
            {
                "subject": str,
                "category": Optional[str],
                "docs_name": Optional[str],
                "dialog": Optional[str],  # 이전 대화록
                "timestamp": float
            }
        """
        try:
            value = self._execute_with_retry(self.r.get, self._KEY_CONTEXT)
            if not value:
                return None
            context = json.loads(value)
            print(f"[RedisManager] 맥락 로드 완료: {context.get('subject', 'N/A')}")
            return context
        except Exception as e:
            print(f"[RedisManager] 맥락 로드 실패: {e}")
            return None

    def clear_context(self) -> bool:
        """
        저장된 주제 맥락을 삭제합니다.
        
        Returns:
            삭제 성공 여부
        """
        try:
            result = self._execute_with_retry(self.r.delete, self._KEY_CONTEXT)
            if result:
                print(f"[RedisManager] 맥락 삭제 완료")
            return result is not None
        except Exception as e:
            print(f"[RedisManager] 맥락 삭제 실패: {e}")
            return False

redis_manager = RedisManager()