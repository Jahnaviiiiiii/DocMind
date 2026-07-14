import os
from langchain_google_genai import ChatGoogleGenerativeAI
from prompts import REPORT_GENERATOR_PROMPT

class ReportGenerationError(Exception):
    """Custom exception raised when report generation fails."""
    pass

def generate_report(info):
    """
    Generates a structured professional report from context information.
    Handles API key validation and runtime errors safely.
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ReportGenerationError("Google Gemini API key is missing. Please configure 'GOOGLE_API_KEY' in your .env file.")
        
    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            api_key=api_key,
            temperature=0.2
        )
        prompt_text = REPORT_GENERATOR_PROMPT.format(info=info)
        response = llm.invoke(prompt_text)
        return response.content
    except Exception as e:
        err_msg = str(e)
        if "api key" in err_msg.lower() or "invalid" in err_msg.lower() or "key not found" in err_msg.lower():
            raise ReportGenerationError("Invalid Google Gemini API key. Please check your credentials.")
        raise ReportGenerationError(f"Report generation service error: {err_msg}")