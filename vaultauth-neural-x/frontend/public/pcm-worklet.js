class PCMRecorder extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) this.port.postMessage(channel.slice().buffer);
    return true;
  }
}
registerProcessor('pcm-recorder', PCMRecorder);
