import subprocess
import sys

def play_audio(file_path):
    """
    Play an MPEG audio file and stop when Enter is pressed in the terminal.
    
    Args:
        file_path (str): Path to the MPEG audio file
    """
    try:
        # Start playing audio with ffplay
        process = subprocess.Popen(
            ['ffplay', '-nodisp', '-autoexit', file_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        
        print("Playing audio... Press Enter to stop.")
        input()
        
        # Terminate the process
        process.terminate()
        process.wait()
        print("Audio stopped.")
        
    except FileNotFoundError:
        print("Error: ffplay not found. Install ffmpeg.")
    except Exception as e:
        print(f"Error: {e}")


