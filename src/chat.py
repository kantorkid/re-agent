from src.agent import run_agent

def main():
    print("Real Estate Team assistant. Type 'quit' to exit.\n")
    messages = []
    while True:
        try:
            user_text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if user_text.lower() in ("quit", "exit"):
            break
        if user_text == "":
            continue
        messages.append({"role": "user", "content": user_text})
        reply = run_agent(messages)
        messages.append({"role": "assistant", "content": reply})
        print(f"\nAgent: {reply}\n")

if __name__ == "__main__":
    main()