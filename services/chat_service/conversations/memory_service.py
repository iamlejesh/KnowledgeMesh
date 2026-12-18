
from infrastructure.llm.groq_client import generate_answer


def update_conversation_memory(existing_memory, conversation_history):

    system_prompt = """
    You are a conversation memory manager.
    Create a concise summary of important information from the conversation.

    Preserve:
    - User preferences
    - Important facts
    - Ongoing tasks and projects
    - Decisions and requirements
    - Relevant context for future questions

    Do not include unnecessary greetings or repeated information.
    Do not invent information.
    Return only the updated memory summary.
    """

    user_prompt = f"""
    Existing memory:
    {existing_memory or "No previous memory"}

    Recent conversation:
    {conversation_history}

    Update the memory using both sources.
    """

    return generate_answer(system_prompt, user_prompt)
