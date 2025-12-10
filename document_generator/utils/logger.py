"""
로깅 설정
"""

import sys
from loguru import logger
from config import LOGS_DIR, LOG_LEVEL


def get_logger():
    """로거 설정 및 반환"""
    
    # 기본 핸들러 제거
    logger.remove()
    
    # 콘솔 출력
    logger.add(
        sys.stdout,
        level=LOG_LEVEL,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
    )
    
    # 파일 출력
    logger.add(
        LOGS_DIR / "processor.log",
        rotation="10 MB",
        retention="7 days",
        level=LOG_LEVEL,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}"
    )
    
    return logger


# 싱글톤
logger = get_logger()

