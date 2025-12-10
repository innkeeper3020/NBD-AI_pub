"""
LangChain 기반 LLM 인터페이스

모든 LLM 제공자를 통일된 인터페이스로 사용할 수 있습니다.
- Ollama (로컬)
- OpenAI (GPT-4, GPT-3.5 등)
- Google Gemini (Gemini 2.0 Flash, 1.5 Pro 등)
- Anthropic Claude (Claude 3.5 등)
"""

import os
from typing import Optional, Iterator
from langchain_core.language_models import BaseLLM


# 싱글톤 인스턴스
_default_llm: Optional[BaseLLM] = None


def get_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    **kwargs
) -> BaseLLM:
    """
    LLM 생성 (스마트 싱글톤)
    
    파라미터 없음 → 싱글톤 반환 (환경변수 기반)
    파라미터 있음 → 새 인스턴스 생성
    
    환경변수:
        LLM_PROVIDER: 제공자 (ollama, openai, gemini, anthropic)
        LLM_MODEL: 모델명
        LLM_BASE_URL: Ollama 서버 URL (ollama 사용 시)
        OPENAI_API_KEY: OpenAI API 키
        GEMINI_API_KEY: Gemini API 키
        ANTHROPIC_API_KEY: Anthropic API 키
    
    Args:
        provider: LLM 제공자 (None이면 환경변수 사용)
        model: 모델명 (None이면 환경변수 사용)
        **kwargs: 추가 파라미터 (temperature, api_key 등)
    
    Returns:
        BaseLLM: LangChain LLM 인스턴스
    
    Examples:
        # 싱글톤 (환경변수 기반)
        llm = get_llm()
        
        # 다른 제공자/모델 사용
        llm_openai = get_llm(provider="openai", model="gpt-4")
        llm_gemini = get_llm(provider="gemini", model="gemini-2.0-flash-exp")
        
        # 설정 변경
        llm_hot = get_llm(temperature=0.9)
    """
    global _default_llm
    
    # 파라미터가 주어지면 새 인스턴스 생성
    if provider is not None or model is not None or kwargs:
        return _create_llm(provider, model, **kwargs)
    
    # 파라미터 없으면 싱글톤 반환
    if _default_llm is None:
        _default_llm = _create_llm()
    
    return _default_llm


def _create_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    **kwargs
) -> BaseLLM:
    """
    LLM 인스턴스 생성 (내부 함수)
    
    Args:
        provider: LLM 제공자
        model: 모델명
        **kwargs: 추가 파라미터
    
    Returns:
        BaseLLM 인스턴스
    
    Raises:
        ValueError: 지원하지 않는 제공자
        ImportError: 필요한 패키지 미설치
    """
    provider = provider or os.getenv("LLM_PROVIDER", "ollama")
    print(f"provider: {provider}")
    
    # 공통 파라미터 처리 (명시적 전달 > 환경변수 > 생략)
    # kwargs에 없을 때만 환경변수에서 읽어서 추가
    if "temperature" not in kwargs:
        env_temp = os.getenv("LLM_TEMPERATURE", 0.3)
        if env_temp is not None:
            kwargs["temperature"] = float(env_temp)
    
    if "top_p" not in kwargs:
        env_top_p = os.getenv("LLM_TOP_P", 0.95)
        if env_top_p is not None:
            kwargs["top_p"] = float(env_top_p)
    
    if "max_tokens" not in kwargs:
        env_max_tokens = os.getenv("LLM_MAX_TOKENS")
        if env_max_tokens is not None:
            kwargs["max_tokens"] = int(env_max_tokens)
    
    if "top_k" not in kwargs:
        env_top_k = os.getenv("LLM_TOP_K", 20)
        if env_top_k is not None:
            kwargs["top_k"] = int(env_top_k)
    
    if "min_p" not in kwargs:
        env_min_p = os.getenv("LLM_MIN_P", 0.1)
        if env_min_p is not None:
            kwargs["min_p"] = float(env_min_p)
    
    if provider == "ollama":
        from langchain_ollama import ChatOllama
        model = model or os.getenv("LLM_MODEL", "gpt-oss:20b")
        print(f"model: {model}")
        # base_url은 보안상 환경변수만 사용
        base_url = os.getenv("LLM_BASE_URL", "http://ollama:11434")
        
        return ChatOllama(model=model, base_url=base_url, **kwargs)
    
    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        model = model or os.getenv("LLM_MODEL", "gpt-4")
        print(f"model: {model}")
        # api_key는 보안상 환경변수만 사용
        api_key = os.getenv("OPENAI_API_KEY")
        
        return ChatOpenAI(model=model, api_key=api_key, **kwargs)
    
    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        model = model or os.getenv("LLM_MODEL", "gemini-2.5-pro")
        print(f"model: {model}")
        
        # api_key는 보안상 환경변수만 사용
        api_key = os.getenv("GEMINI_API_KEY")
        
        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, **kwargs)
    
    elif provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        model = model or os.getenv("LLM_MODEL", "claude-3-5-sonnet-20241022")
        print(f"model: {model}")
        # api_key는 보안상 환경변수만 사용
        api_key = os.getenv("ANTHROPIC_API_KEY")
        
        return ChatAnthropic(model=model, api_key=api_key, **kwargs)
    
    else:
        raise ValueError(
            f"지원하지 않는 LLM 제공자: {provider}\n"
            f"지원 제공자: ollama, openai, gemini, anthropic"
        )


def reset_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    **kwargs
) -> BaseLLM:
    """
    싱글톤 LLM 인스턴스를 재생성합니다 (개발용)
    
    런타임에 LLM 설정을 변경하고 싶을 때 사용합니다.
    이후 get_llm() 호출 시 새로 설정된 인스턴스가 반환됩니다.
    
    Args:
        provider: LLM 제공자
        model: 모델명
        **kwargs: 생성 파라미터 (temperature, max_tokens 등)
    
    Returns:
        새로 생성된 BaseLLM 인스턴스
    
    Examples:
        # 온도 변경
        reset_llm(temperature=0.9)
        
        # 모델 변경
        reset_llm(provider="openai", model="gpt-4")
        
        # 여러 설정 동시 변경
        reset_llm(
            temperature=0.8,
            max_tokens=2048,
            top_p=0.9
        )
    """
    global _default_llm
    _default_llm = _create_llm(provider, model, **kwargs)
    return _default_llm
