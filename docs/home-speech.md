# Hearing a conversation in a shared room

**Design proposal · 15 December 2026**

Postie asks whether I want a phrase in French. I say “yes” and expect an answer. If someone asks me about opening the window just before I say “yes,” Postie should let that exchange continue. A person can also turn back and explicitly resume French. Repeat the comparison with a question about a travel reminder. An unrelated answer must leave the queue untouched.

## What reaches Home today

The [Apple client](../iOS/Postie/Sensors.swift) uses Apple speech recognition. The Mac requires on-device recognition after WebRTC echo processing. The iPhone leaves the recognition mode to Apple. For the first MVP, the [client](../iOS/Postie/Companion.swift) checks for “Postie” or “Hey Postie” at the start of a new voice request. A tap and a short [follow-up window](../Home/README.md#attention-and-speech) also allow input. Stop works immediately. Accepted speech travels as text, a microphone flag and optional image and facing evidence. The [Home event schema](../Home/events.py) accepts no microphone waveform, speaker track or overlap annotation. The [Pi terminal](../interfaces/pi.py) supports text and camera input.

In a diagnostic across five fictional tasks, an immediate answer, an answer to someone else and a delayed answer to that person produced identical final model input within each task. The first exchanges were scripted, with a live Gemini 4 Hydrogen decision at the end. All ten side exchanges generated unwanted replies. Adding just elapsed time and an intervening transcript left seven. These are constructed decisions with simulated delivery. They establish a missing distinction in the input and give no estimate of the room error rate.

The [shared-room comparison](../benchmarks/evidence/participation-v1.md) explicitly enables intervening speech and brief contributions to open questions. This remains an experiment outside the default assistant. Actual speaker tracks and overlapping voices remain open work.

## Target ownership

The same Home application should work on a Linux DGX Spark host or cluster and an AMD home computer. A family should be able to run the conversation without an Apple endpoint or a cloud model. A deployment may select different inference libraries and model weights while preserving the same behaviors.

1. **Device** captures time-stamped audio, synchronizes echo cancellation with local playback and sends audio frames to Home on a separate media connection. Keep immediate stop, mute, loss and stale playback cancellation independent of recognition or network round trips. Preserve explicit typed questions.
2. **Home speech processing** keeps one ordered stream per input device. Associate audio with session, visit and capture time. Feed the same source to each candidate in an experiment, resampling inside its adapter. Return time ranges, anonymous speaker tracks, overlap, provisional or final words and confidence when available. Preserve uncertainty and revisions. One worker can own a stream on a cluster without distributing individual frames between nodes.
3. **[Home Core](../Home/core.py)** combines those observations with the most recent delivered question, elapsed time and attention cues. It decides who is addressing Postie and whether to respond or act. Keep provisional and overheard words separate from committed dialogue. A revised transcription cannot repeat an action. A late result from a retired visit cannot answer the next visitor. Playback completion still comes from the device.

Today the Mac can host Home and use cloud inference. The speech interface should allow a household worker to replace that service without changing task skills or clients. Test new recognition alongside the existing path first, with only the current path permitted to speak or act.

## Candidate order

| Trial | Question it answers |
| --- | --- |
| [NeMo Speech with Nemotron 3 Diarization and Multitalker Parakeet](https://huggingface.co/nvidia/Nemotron-3-Diarization/blob/main/ASR_INTEGRATION_GUIDE.md) | Can one stream per active speaker preserve two simultaneous English requests? Compare multilingual Nemotron 3.5 ASR Streaming with speaker masking in the same setup. Include the time and memory cost of additional speakers. |
| [VibeVoice-ASR-Streaming 1.5B and 7B](https://arxiv.org/html/2609.02812v1) | Does predicting words and speaker labels together improve attribution? The paper estimates two seconds of average algorithmic attribution delay for released configurations. Measure the time until a short reply is usable. Immediate stop cannot wait for that label. |
| [WhisperX](https://github.com/m-bain/whisperX) with Whisper large-v3 and pyannote, and [Nemotron 3.5 Transcribe](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B) | How much can a second pass recover from a complete recording? WhisperX documents overlap limitations. NVIDIA describes Transcribe as offline. Use these as comparisons and annotation aids. Have listeners resolve incorrect words and intended recipients. |

**Portability experiment.** Compare the NVIDIA pipeline with [Transformers streaming ASR](https://huggingface.co/docs/transformers/v5.19.0/en/model_doc/nemotron3_5_asr) and [streaming diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) on PyTorch. Try the latter on CUDA and on a [supported AMD ROCm system](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/native_linux/native_linux_compatibility.html). The two components alone do not establish that the combined system can decode both overlapping voices. A [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) CPU streaming recognizer provides a cross-architecture baseline for audio ingestion and transcription. Verify speaker attribution separately.

The diarization model lists DGX Spark. [NVIDIA's support matrix](https://docs.nvidia.com/nim/speech/latest/reference/support-matrix/asr.html) lists specific ASR deployments. Neither verifies this complete pipeline on Spark or AMD. Record the exact host, architecture, driver, model revision, runtime, precision and peak memory. Test with dialogue and speech synthesis active. Verify an offline run on each target before claiming portability. Other dependencies include [Apple vision cues](../iOS/Postie/Sensors.swift), [EventKit](../iOS/Postie/EventKitPort.swift) and [Home's MapKit route lookup](../Home/schedule.py).

## What would change the choice

Replay the same held-out sessions at capture speed, with no future audio available. Include quiet speech, household noise, television, concurrent speakers, a genuine interruption during Postie's reply and a person leaving mid-request. Compare the current client, new transcripts alone and then speaker evidence with the same Home decision model. Count speaker-attributed word errors, errors in names or times, unwanted audible interruptions per occupied hour, missed requests per directed request, unintended actions, time to first sound and time to silence. Keep timeouts and uncertain labels visible.

Prefer the simplest combination that reduces unwanted interruptions while preserving wanted help, prompt stops and correct task effects on both hosts. If accurate speaker labels still lead to the wrong audience, investigate how Home uses the evidence. Keep [B1](../benchmarks/datasets/behavior-v1/README.md) and [H2](../benchmarks/datasets/README.md) separate from the new audio trials.
