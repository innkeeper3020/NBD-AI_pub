"""
final_reviewer 에이전트
최종 결과물 검토 및 교정
- 목적 부합 여부 검토
- 템플릿 준수 여부 검토
- 이상한 문장/내용 검토 및 교정
- 동일한 것을 지칭하지만 다르게 적혀있는 표현 통일
- [new] 접두어 검증 및 교정 (태그 손상 확인, 줄 시작 위치 확인)
"""

import sys
import os
import re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

from langchain_core.messages import AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from shared.model.llm import get_llm
from models import State
from utils.logger import logger


def validate_and_fix_new_tags(content: str) -> str:
    """
    [new] 태그 검증 및 자동 교정
    
    Args:
        content: 문서 내용
        
    Returns:
        교정된 문서 내용
    """
    lines = content.split('\n')
    fixed_lines = []
    changes_made = False
    
    for line in lines:
        original_line = line
        
        # 손상된 [new] 태그 패턴 찾기 및 교정
        # 패턴: [new, [new], [ new ], new], [NEW], [New], [ne w] 등
        # 올바른 형식: [new] (줄 시작 부분에 위치)
        
        # 1. 손상된 [new] 태그를 올바른 형식으로 교정
        # 대소문자 구분 없이 [new] 패턴 찾기 (구체적인 패턴부터 처리)
        new_tag_patterns = [
            (r'\[ new \]', '[new]'),  # 공백 포함 (양쪽)
            (r'\[ new\]', '[new]'),  # 왼쪽 공백
            (r'\[new \]', '[new]'),  # 오른쪽 공백
            (r'\[ne\s+w\]', '[new]'),  # 중간 공백
            (r'\[n\s+ew\]', '[new]'),  # 중간 공백
            (r'\[n\s+e\s+w\]', '[new]'),  # 여러 공백
            (r'\[NEW\]', '[new]'),  # 대문자
            (r'\[New\]', '[new]'),  # 첫 글자만 대문자
            (r'\[nEw\]', '[new]'),  # 혼합
            (r'\[neW\]', '[new]'),  # 혼합
            (r'\[NeW\]', '[new]'),  # 혼합
            (r'\[nEW\]', '[new]'),  # 혼합
            (r'\[new', '[new]'),  # 닫는 괄호 누락
            (r'new\]', '[new]'),  # 여는 괄호 누락
        ]
        
        for pattern, replacement in new_tag_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                # 손상된 태그를 올바른 형식으로 교정
                line = re.sub(pattern, replacement, line, flags=re.IGNORECASE)
                changes_made = True
        
        # 2. [new] 태그가 줄 중간이나 끝에 있는 경우 줄 시작으로 이동
        # 예: "- 기존 내용 [new] 새로운 내용" → "- [new] 새로운 내용"
        if '[new]' in line:
            # 리스트 항목인 경우 (- 또는 * 또는 숫자.)
            list_pattern = r'^(\s*[-*•]\s*)(.*?)(\[new\].*)$'
            match = re.match(list_pattern, line)
            if match:
                prefix = match.group(1)
                before_new = match.group(2).strip()
                after_new = match.group(3)
                # [new] 이후 내용만 남기고 앞부분 제거
                if before_new:  # [new] 앞에 내용이 있는 경우만 교정
                    line = f"{prefix}[new] {after_new.replace('[new]', '').strip()}"
                    changes_made = True
            # 일반 텍스트 줄에서 [new]가 중간에 있는 경우
            elif not line.strip().startswith('[new]') and '[new]' in line:
                # [new]를 찾아서 줄 시작으로 이동 (들여쓰기는 유지)
                indent_match = re.match(r'^(\s*)', line)
                indent = indent_match.group(1) if indent_match else ''
                # [new]와 그 이후 내용 추출
                new_match = re.search(r'\[new\](.*?)$', line)
                if new_match:
                    after_new = new_match.group(1).strip()
                    # [new] 앞의 내용 제거
                    line = f"{indent}[new] {after_new}"
                    changes_made = True
        
        # 3. [new] 뒤에 공백이 없는 경우 공백 추가
        # 예: "[new]내용" → "[new] 내용"
        if re.search(r'\[new\][^\s\]]', line):  # [new] 뒤에 공백이나 ]가 아닌 문자가 바로 오는 경우
            line = re.sub(r'\[new\]([^\s\]]+)', r'[new] \1', line)
            changes_made = True
        
        # 4. 한 줄에 [new]가 여러 번 나타나는 경우 첫 번째만 유지
        new_count = line.count('[new]')
        if new_count > 1:
            # 첫 번째 [new]만 유지하고 나머지 제거
            parts = line.split('[new]', 1)
            rest = parts[1] if len(parts) > 1 else ''
            # 나머지 부분에서 [new] 제거
            rest = rest.replace('[new]', '')
            line = parts[0] + '[new]' + rest
            changes_made = True
        
        fixed_lines.append(line)
    
    fixed_content = '\n'.join(fixed_lines)
    
    if changes_made:
        logger.debug("[new] 태그 자동 교정 완료")
    
    return fixed_content


def final_reviewer(state: State) -> State:
    """
    최종 결과물 검토 및 교정
    
    검토 항목:
    1. 이상한 문장이나 어울리지 않는 내용 (한자, 일본어 등 인식 오류)
    2. 동일한 것을 지칭하지만 다르게 적혀있는 표현 통일
    3. [new] 접두어 검증 및 교정 (태그 손상 확인, 줄 시작 위치 확인)
    """
    logger.info("=== FINAL REVIEWER 시작 ===")
    
    subject = state.get("subject", "")
    docs_contents = state.get("docs_contents", "")
    dialog = state.get("dialog", "")
    
    # 프롬프트
    prompt = PromptTemplate.from_template("""
당신은 문서의 최종 검토 및 교정을 담당하는 전문가입니다.

문서의 구조와 형식을 유지하며, 다음 항목들을 검토하고 교정하세요(아래 내용은 당신이 준수해야 하는 검토 항목이며, 그 내용 자체를 문서에 포함하지 마세요):

1. **이상한 문장/내용 검토 및 교정**
   - 한자, 일본어 등 인식 오류로 인한 것으로 생각되는 내용 제거 또는 교정
   - 전체 문서에서 어울리지 않는 내용 제거 또는 교정
   - 문법 오류나 어색한 표현 교정
   - 의미가 불명확한 문장 교정

2. **표현 통일**
   - 동일한 것을 지칭하지만 다르게 적혀있는 표현들을 찾아서 하나의 표현으로 통일
   - 예: "배송 지연", "배송지연", "배송지연 문제" → "배송 지연"으로 통일
   - 예: "고객 문의", "고객문의", "고객 문의사항" → "고객 문의"로 통일
   - 오인식이나 오타로 인해 같은 것을 다르게 표현한 경우 통일
   - 통일할 표현은 가장 정확하고 자연스러운 표현을 선택

3. **[new] 접두어 검증 및 교정**
   - [new] 태그가 올바른 형식인지 확인 (`[new]` - 소문자, 공백 없음)
   - 손상된 태그 (`[new`, `[NEW]`, `[ new ]` 등)를 `[new]`로 교정
   - [new] 접두어가 줄 시작 부분에 위치하고 뒤에 공백이 있는지 확인
   - 줄 중간이나 끝에 있는 [new] 태그를 줄 시작으로 이동
   - 한 줄에 [new]가 여러 번 나타나면 첫 번째만 유지

**중요 지침:**
- 교정된 전체 문서를 출력하세요
- 변경 사항이 없다면 원본 문서를 그대로 출력하세요
- 출력은 바로 문서로 사용되므로, 별도의 설명이나 주석 없이 교정된 문서 내용만 출력하세요
- 문서 구조와 형식은 반드시 유지하세요
- 문서내 기존 이모티콘은 유지하세요

(참고)주제: 
{subject}

(참고)대화 내용:
{dialog}

검토할 문서:
{docs_contents}

교정된 문서:
    """)
    
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    
    try:
        reviewed_content = chain.invoke({
            "subject": subject,
            "dialog": dialog,
            "docs_contents": docs_contents
        })
        
        # [new] 태그 추가 검증 및 자동 교정
        # reviewed_content = validate_and_fix_new_tags(reviewed_content)
        
        # 교정 전후 비교 로깅
        if reviewed_content.strip() != docs_contents.strip():
            logger.info("✅ 문서 교정 완료 (변경 사항 있음)")
            # 변경 사항 요약 (간단히)
            original_lines = len(docs_contents.split('\n'))
            reviewed_lines = len(reviewed_content.split('\n'))
            logger.debug(f"   원본: {original_lines}줄 → 교정: {reviewed_lines}줄")
            
            # [new] 태그 개수 확인
            original_new_count = docs_contents.count('[new]')
            reviewed_new_count = reviewed_content.count('[new]')
            if original_new_count != reviewed_new_count:
                logger.debug(f"   [new] 태그: {original_new_count}개 → {reviewed_new_count}개")
        else:
            logger.info("✅ 문서 검토 완료 (변경 사항 없음)")
        
        return {
            "docs_contents": reviewed_content,
            "messages": state["messages"] + [
                AIMessage("[FINAL_REVIEWER] 문서 검토 및 교정 완료")
            ]
        }
    except Exception as e:
        logger.error(f"문서 검토 중 오류 발생: {e}")
        logger.warning("원본 문서 그대로 사용")
        return {
            "messages": state["messages"] + [
                AIMessage(f"[FINAL_REVIEWER] 검토 실패, 원본 사용: {e}")
            ]
        }

