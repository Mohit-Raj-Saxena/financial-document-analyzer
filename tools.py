## Importing libraries and files
import os
from dotenv import load_dotenv
load_dotenv()

from crewai.tools import BaseTool
from crewai_tools import SerperDevTool
import pdfplumber

# -----------------------------------------
# Search Tool
# -----------------------------------------
search_tool = SerperDevTool()

# -----------------------------------------
# Financial Document Reader Tool
# -----------------------------------------
class FinancialDocumentTool(BaseTool):
    name: str = "Financial Document Reader"
    description: str = "Reads and extracts text from a financial PDF document."

    def _run(self, path: str = "data/sample.pdf") -> str:
        try:
            full_report = ""

            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    content = page.extract_text()
                    if content:
                        while "\n\n" in content:
                            content = content.replace("\n\n", "\n")
                        full_report += content + "\n"

            return full_report if full_report else "No content extracted."

        except Exception as e:
            return f"Error reading PDF: {str(e)}"

# -----------------------------------------
# Investment Analysis Tool
# -----------------------------------------
class InvestmentTool(BaseTool):
    name: str = "Investment Analysis Tool"
    description: str = "Performs structured investment analysis on financial document text."

    def _run(self, financial_document_data: str) -> str:
        if not financial_document_data:
            return "No financial data provided."

        return (
            "Investment Analysis Summary:\n"
            "Evaluate revenue growth, profitability, debt levels, and cash flow trends "
            "based on the provided document."
        )

# -----------------------------------------
# Risk Assessment Tool
# -----------------------------------------
class RiskTool(BaseTool):
    name: str = "Risk Assessment Tool"
    description: str = "Analyzes financial data to identify potential risk factors."

    def _run(self, financial_document_data: str) -> str:
        if not financial_document_data:
            return "No financial data provided."

        return (
            "Risk Assessment Summary:\n"
            "- Review liquidity risk\n"
            "- Assess leverage risk\n"
            "- Evaluate market exposure\n"
            "- Identify regulatory risks"
        )