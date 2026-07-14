import os
from pypdf import PdfReader
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from tools.pdf_reader import read_pdf, PDFExtractionError

VECTOR_STORE_DIR = os.path.join("vectorstore", "indices")

def get_vector_store_path(session_id):
    """Gets the path to the FAISS vector store folder for a session."""
    return os.path.join(VECTOR_STORE_DIR, session_id)

def create_vector_store_from_pdfs(uploaded_files):
    """Creates a FAISS vector store from a list of uploaded PDF files, tracking page numbers."""
    all_documents = []
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100
    )
    
    for pdf in uploaded_files:
        try:
            # Perform robust PDF extraction (raises PDFExtractionError if encrypted/corrupted/empty/scanned)
            read_pdf(pdf)
            
            # Re-read page by page to assign correct page numbers to the chunk metadata
            reader = PdfReader(pdf)
            for page_idx, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    chunks = splitter.split_text(page_text)
                    for chunk in chunks:
                        all_documents.append(
                            Document(
                                page_content=chunk,
                                metadata={
                                    "source": pdf.name,
                                    "page": page_idx + 1  # 1-indexed page number
                                }
                            )
                        )
        except PDFExtractionError as e:
            raise ValueError(f"Failed to process '{pdf.name}': {str(e)}")
        except Exception as e:
            raise ValueError(f"Unexpected error in '{pdf.name}': {str(e)}")
            
    if not all_documents:
        raise ValueError("No text chunks could be extracted from the uploaded files.")
        
    try:
        embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        vector_store = FAISS.from_documents(
            documents=all_documents,
            embedding=embeddings
        )
        return vector_store
    except Exception as e:
        raise RuntimeError(f"Failed to build vector search index: {str(e)}")

def save_vector_store(vector_store, session_id):
    """Saves the vector store for a session."""
    path = get_vector_store_path(session_id)
    os.makedirs(path, exist_ok=True)
    vector_store.save_local(path)

def load_vector_store(session_id):
    """Loads the vector store for a session if it exists."""
    path = get_vector_store_path(session_id)
    # Check if index files exist in path
    if os.path.exists(path) and os.path.exists(os.path.join(path, "index.faiss")):
        try:
            embeddings = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            )
            return FAISS.load_local(
                path,
                embeddings,
                allow_dangerous_deserialization=True
            )
        except Exception as e:
            print(f"Error loading vector store: {e}")
            return None
    return None

def get_chunk_count(vector_store):
    """Gets the total number of text chunks in the vector store."""
    if vector_store is not None:
        try:
            return vector_store.index.ntotal
        except Exception:
            return 0
    return 0
