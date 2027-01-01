# Borewell Echo Depth

A single web page that measures borewell water depth with sound, using only a phone's browser.

The phone plays short chirps into the borewell, records the echo from the water surface, averages several echoes, and shows the depth.

- Open: https://haricb33-pixel.github.io/borewell-echo/ (after GitHub Pages is enabled)
- Works in Chrome on Android. The page needs https for microphone access.
- All processing happens on the phone. Nothing is uploaded.

## Use

1. Pump off, borewell cap open, quiet surroundings.
2. Phone volume to max, tap **Start**, allow the microphone.
3. During the countdown, hold the phone at the opening with its bottom edge (speaker and mic) pointing down. Cover with a cloth.
4. Tie the phone securely if it goes inside the pipe.
5. Three beeps means done. Read the depth. Repeat 2 to 3 times.
6. Calibrate once with a depth measured by rope.

## Test

`test/run_test.py` runs the signal processing on simulated echoes in headless Chrome.
