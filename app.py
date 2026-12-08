"""Command-line chat for the PNU Graduate Academic Information Assistant.

Usage:
    python app.py              # chat (downloads the official PDFs at startup)
    python app.py --offline    # use the PDFs in ./data instead of downloading
    python app.py --debug      # also show tool calls, chunks read, tokens and latency
"""

import argparse

from src.agent import AcademicAgent
from src.llm import DailyLimitReached
from src.logger import log_interaction

LIMIT_MESSAGE = ("현재 AI 서비스 사용 한도에 도달했거나 API 키가 거부되었습니다. 잠시 후 다시 시도해 주세요. "
                 "(학과 정보, 전공 요약의 1·2부는 계속 이용할 수 있습니다.)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--debug", action="store_true", help="show tool calls and token usage")
    args = parser.parse_args()

    print("공식 자료를 불러오는 중...")
    agent = AcademicAgent(offline=args.offline)

    print("\n========================================")
    print("   PNU GRADUATE ACADEMIC ASSISTANT")
    print("========================================")
    print("대학원 학사 정보에 관해 질문하세요. 종료: exit\n")

    while True:
        question = input("You: ").strip()
        if question.lower() == "exit":
            break
        if not question:
            continue
        try:
            result = agent.ask(question)
        except DailyLimitReached as error:
            print("\nAssistant:", LIMIT_MESSAGE)
            print(f"[detail: {str(error)[:160]}]" if args.debug else "")
            print("\n----------------------------------------")
            continue
        log_interaction(result)
        print("\nAssistant:", result["answer"])
        if args.debug:
            tools = [f"{c['tool']}({c['args'].get('query') or c['args'].get('chunk_id', '')})"
                     for c in result["tool_calls"]]
            print(f"\n[intent={result['intent']} tokens={result['total_tokens']} "
                  f"latency={result['latency_s']}s]\n[tools: {', '.join(tools) or '-'}]")
        print("\n----------------------------------------")


if __name__ == "__main__":
    main()
