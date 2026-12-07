"""Entry point for Hugging Face Spaces (Gradio SDK) and for ``python app.py``."""
from pepscout.app import build_interface

demo = build_interface()

if __name__ == "__main__":
    demo.launch()
