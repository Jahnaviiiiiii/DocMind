import pypdf

class PDFExtractionError(Exception):
    """Custom exception raised when PDF extraction fails (e.g., corrupted or encrypted file)."""
    pass

def read_pdf(uploaded_file):
    """
    Extracts all text from an uploaded PDF file safely.
    Raises PDFExtractionError if the file is corrupted, encrypted, or unreadable.
    """
    try:
        reader = pypdf.PdfReader(uploaded_file)
        if reader.is_encrypted:
            raise PDFExtractionError("The PDF file is encrypted/password-protected. Please decrypt it first.")
        
        if len(reader.pages) == 0:
            raise PDFExtractionError("The PDF file contains no pages.")
            
        text = ""
        for i, page in enumerate(reader.pages):
            try:
                page_text = page.extract_text()
                if page_text:
                    text += page_text
            except Exception as e:
                # Log page extraction error but try to continue with other pages
                print(f"Warning: Failed to extract text from page {i+1}: {e}")
                
        if not text.strip():
            raise PDFExtractionError("No readable text could be extracted from the PDF. The file might be scanned/image-only. Try OCR pre-processing.")
            
        return text
    except pypdf.errors.PdfReadError as e:
        raise PDFExtractionError(f"Corrupted or invalid PDF structure: {str(e)}")
    except Exception as e:
        if isinstance(e, PDFExtractionError):
            raise
        raise PDFExtractionError(f"Unexpected error reading PDF file: {str(e)}")
