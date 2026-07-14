import os
import json
import zipfile
import io
from datetime import datetime
from fpdf import FPDF
from memory.history import get_chat_history
from memory.sessions import SessionManager

def clean_for_pdf(text):
    """
    Sanitizes text to avoid encoding errors in standard FPDF fonts (latin-1 only).
    """
    if not text:
        return ""
    replacements = {
        '\u201c': '"', '\u201d': '"',
        '\u2018': "'", '\u2019': "'",
        '\u2013': "-", '\u2014': "--",
        '\u2022': "*", '\u2192': "->",
        '\u200b': "", '\u00a0': " ",
        '🧠': "[DocMind]", '🌐': "[Web]",
        '📄': "[PDF]", '🧩': "[Chunk]",
        '💬': "[Chat]", '⚡': "[Index]",
        '🗑️': "[Clear]", '➕': "[Create]",
        '✏️': "[Rename]", '⬇️': "[Download]",
        '🟢': "[Active]", '🔴': "[Inactive]"
    }
    cleaned = text
    for k, v in replacements.items():
        cleaned = cleaned.replace(k, v)
    # Keep only characters map-able in latin-1
    return cleaned.encode('latin-1', 'ignore').decode('latin-1')

def generate_session_markdown(session_id, session_name, uploaded_pdfs):
    """
    Generates a consolidated Markdown string containing all conversations,
    reports, and references for a given session.
    """
    chat_history = get_chat_history(session_id)
    
    md_content = []
    md_content.append(f"# Research Session: {session_name}")
    md_content.append(f"**Exported At:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md_content.append(f"**Session ID:** {session_id}")
    
    md_content.append("\n## 📄 Uploaded PDF References")
    if uploaded_pdfs:
        for pdf in uploaded_pdfs:
            md_content.append(f"- {pdf}")
    else:
        md_content.append("*No document references uploaded in this session.*")
        
    md_content.append("\n## 💬 Conversation History")
    if not chat_history:
        md_content.append("*No conversations recorded in this session.*")
    else:
        for idx, entry in enumerate(chat_history):
            if entry.get("is_report"):
                continue # Skip report generation in regular chat list, we display them under reports
            
            md_content.append(f"\n### Turn {idx+1}")
            md_content.append(f"**Timestamp:** {entry.get('timestamp', '')[:16].replace('T', ' ')}")
            md_content.append(f"**Search Mode:** {entry.get('search_mode', 'N/A')}")
            md_content.append(f"**User Question:** {entry.get('question', '')}")
            md_content.append(f"**Assistant Response:**\n{entry.get('response', '')}")
            
            if entry.get("sources"):
                md_content.append("\n**Sources Cited:**")
                unique_srcs = sorted(list(set(entry["sources"])))
                for src in unique_srcs:
                    md_content.append(f"- {src}")
            md_content.append("\n---")
            
    md_content.append("\n## 📝 Generated Research Reports")
    reports = [e for e in chat_history if e.get("is_report")]
    if not reports:
        md_content.append("*No research reports generated in this session.*")
    else:
        for idx, report in enumerate(reports):
            md_content.append(f"\n### Report {idx+1}: {report.get('question', '')}")
            md_content.append(f"**Generated On:** {report.get('timestamp', '')[:16].replace('T', ' ')}")
            md_content.append(f"\n{report.get('response', '')}")
            if report.get("sources"):
                md_content.append("\n**Report Sources Cited:**")
                unique_srcs = sorted(list(set(report["sources"])))
                for src in unique_srcs:
                    md_content.append(f"- {src}")
            md_content.append("\n---")
            
    return "\n".join(md_content)

def export_session_to_pdf(session_id, session_name, uploaded_pdfs):
    """
    Generates a PDF binary stream of the session log.
    """
    chat_history = get_chat_history(session_id)
    
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    
    # Title Page/Header
    pdf.set_font("helvetica", "B", 18)
    pdf.cell(0, 15, clean_for_pdf(f"Research Session: {session_name}"), ln=True, align="L")
    pdf.set_font("helvetica", "I", 10)
    pdf.cell(0, 8, clean_for_pdf(f"Exported At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"), ln=True)
    pdf.cell(0, 8, clean_for_pdf(f"Session ID: {session_id}"), ln=True)
    pdf.ln(5)
    
    # Uploaded PDFs Section
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 10, clean_for_pdf("Uploaded PDF References"), ln=True)
    pdf.set_font("helvetica", "", 10)
    if uploaded_pdfs:
        for p in uploaded_pdfs:
            pdf.cell(0, 6, clean_for_pdf(f"- {p}"), ln=True)
    else:
        pdf.cell(0, 6, clean_for_pdf("No document references uploaded in this session."), ln=True)
    pdf.ln(8)
    
    # Conversation History
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 10, clean_for_pdf("Conversation History"), ln=True)
    
    non_reports = [e for e in chat_history if not e.get("is_report")]
    if not non_reports:
        pdf.set_font("helvetica", "I", 10)
        pdf.cell(0, 6, clean_for_pdf("No conversations recorded in this session."), ln=True)
        pdf.ln(5)
    else:
        for idx, entry in enumerate(non_reports):
            pdf.set_font("helvetica", "B", 11)
            ts = entry.get('timestamp', '')[:16].replace('T', ' ')
            mode = entry.get('search_mode', 'N/A')
            pdf.cell(0, 8, clean_for_pdf(f"Turn {idx+1} | {ts} | Mode: {mode}"), ln=True)
            
            # Question
            pdf.set_font("helvetica", "B", 10)
            pdf.cell(0, 6, clean_for_pdf("Q: " + entry.get("question", "")), ln=True)
            
            # Response (multiline)
            pdf.set_font("helvetica", "", 10)
            cleaned_resp = clean_for_pdf(entry.get("response", ""))
            pdf.multi_cell(0, 5, cleaned_resp)
            
            # Sources
            if entry.get("sources"):
                pdf.ln(1)
                pdf.set_font("helvetica", "I", 9)
                unique_srcs = sorted(list(set(entry["sources"])))
                srcs_str = "Sources: " + ", ".join(unique_srcs)
                pdf.multi_cell(0, 5, clean_for_pdf(srcs_str))
            pdf.ln(4)
            pdf.cell(0, 0, "", border="T", ln=True)
            pdf.ln(4)

    # Generated Reports
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 10, clean_for_pdf("Generated Research Reports"), ln=True)
    
    reports = [e for e in chat_history if e.get("is_report")]
    if not reports:
        pdf.set_font("helvetica", "I", 10)
        pdf.cell(0, 6, clean_for_pdf("No research reports generated in this session."), ln=True)
    else:
        for idx, report in enumerate(reports):
            pdf.set_font("helvetica", "B", 12)
            ts = report.get('timestamp', '')[:16].replace('T', ' ')
            pdf.cell(0, 8, clean_for_pdf(f"Report {idx+1}: {report.get('question', '')} ({ts})"), ln=True)
            pdf.ln(2)
            
            pdf.set_font("helvetica", "", 10)
            cleaned_report = clean_for_pdf(report.get("response", ""))
            pdf.multi_cell(0, 5, cleaned_report)
            
            if report.get("sources"):
                pdf.ln(1)
                pdf.set_font("helvetica", "I", 9)
                unique_srcs = sorted(list(set(report["sources"])))
                srcs_str = "Report Sources: " + ", ".join(unique_srcs)
                pdf.multi_cell(0, 5, clean_for_pdf(srcs_str))
            pdf.ln(4)
            pdf.cell(0, 0, "", border="T", ln=True)
            pdf.ln(4)

    buffer = io.BytesIO()
    
    # Get PDF output in a version-independent way
    pdf_output = pdf.output()
    
    if isinstance(pdf_output, str):
        buffer.write(pdf_output.encode("latin-1"))
    elif isinstance(pdf_output, bytearray):
        buffer.write(bytes(pdf_output))
    elif isinstance(pdf_output, bytes):
        buffer.write(pdf_output)
    else:
        buffer.write(bytes(pdf_output))
    
    buffer.seek(0)
    return buffer.getvalue()

def export_session_to_zip(session_id, session_name, uploaded_pdfs):
    """
    Creates a ZIP archive containing all session details, formatted Markdown history,
    and separate reports as markdown files. Returns bytes.
    """
    chat_history = get_chat_history(session_id)
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        # 1. Metadata JSON
        meta = {
            "session_id": session_id,
            "session_name": session_name,
            "exported_at": datetime.now().isoformat(),
            "uploaded_pdfs": uploaded_pdfs
        }
        zip_file.writestr("metadata.json", json.dumps(meta, indent=4))
        
        # 2. Main Markdown session log
        session_md = generate_session_markdown(session_id, session_name, uploaded_pdfs)
        zip_file.writestr("session_history.md", session_md)
        
        # 3. Individual reports
        reports = [e for e in chat_history if e.get("is_report")]
        for idx, report in enumerate(reports):
            # Form clean name for the file
            timestamp = report.get("timestamp", "").replace("-", "").replace(":", "")[:15]
            q_clean = "".join([c if c.isalnum() else "_" for c in report.get("question", "")[:25]]).strip("_")
            report_name = f"reports/report_{timestamp}_{q_clean}.md"
            
            report_md = []
            report_md.append(f"# Report: {report.get('question', '')}")
            report_md.append(f"**Generated At:** {report.get('timestamp', '')}")
            report_md.append(f"\n{report.get('response', '')}")
            if report.get("sources"):
                report_md.append("\n## References")
                for src in sorted(list(set(report["sources"]))):
                    report_md.append(f"- {src}")
            zip_file.writestr(report_name, "\n".join(report_md))
            
    zip_buffer.seek(0)
    return zip_buffer.getvalue()

def generate_session_plain_text(session_id, session_name, uploaded_pdfs):
    """
    Generates a clean plain text version of the session logs (removing markdown headings if possible,
    presenting a clean human-readable text document).
    """
    chat_history = get_chat_history(session_id)
    
    lines = []
    lines.append(f"Research Session: {session_name}")
    lines.append(f"Exported At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Session ID: {session_id}")
    lines.append("")
    lines.append("Uploaded PDF References:")
    if uploaded_pdfs:
        for pdf in uploaded_pdfs:
            lines.append(f"- {pdf}")
    else:
        lines.append("No document references uploaded in this session.")
    lines.append("")
    lines.append("="*40)
    lines.append("Conversation History:")
    lines.append("="*40)
    
    if not chat_history:
        lines.append("No conversations recorded in this session.")
    else:
        for idx, entry in enumerate(chat_history):
            if entry.get("is_report"):
                continue
            lines.append(f"Turn {idx+1}")
            lines.append(f"Timestamp: {entry.get('timestamp', '')[:16].replace('T', ' ')}")
            lines.append(f"Search Mode: {entry.get('search_mode', 'N/A')}")
            lines.append(f"User Question: {entry.get('question', '')}")
            lines.append(f"Assistant Response: {entry.get('response', '')}")
            if entry.get("sources"):
                lines.append("Sources Cited: " + ", ".join(sorted(list(set(entry["sources"])))))
            lines.append("-"*40)
            
    lines.append("")
    lines.append("="*40)
    lines.append("Generated Research Reports:")
    lines.append("="*40)
    reports = [e for e in chat_history if e.get("is_report")]
    if not reports:
        lines.append("No research reports generated in this session.")
    else:
        for idx, report in enumerate(reports):
            lines.append(f"Report {idx+1}: {report.get('question', '')}")
            lines.append(f"Generated On: {report.get('timestamp', '')[:16].replace('T', ' ')}")
            lines.append("")
            lines.append(report.get('response', ''))
            if report.get("sources"):
                lines.append("Report Sources: " + ", ".join(sorted(list(set(report["sources"])))))
            lines.append("-"*40)
            
    return "\n".join(lines)
