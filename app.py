"""Entry point for Hugging Face Spaces (Gradio SDK) and for ``python app.py``."""
from pepscout.app import build_interface

try:  # only exists on Hugging Face ZeroGPU Spaces; harmless elsewhere
    import spaces

    @spaces.GPU
    def _gpu_placeholder():
        return None
except ImportError:
    pass

demo = build_interface()

if __name__ == "__main__":
    demo.launch()
