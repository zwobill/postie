#include "PostieAEC.h"
#include "modules/audio_processing/include/audio_processing.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <memory>
#include <vector>

struct Reference {
    double start;
    std::vector<float> pcm;
};

// The render reference is immutable once scheduled. Only the mic tap calls
// the WebRTC processor, with adjacent 10 ms frames regardless of tap size.
struct PostieAEC {
    rtc::scoped_refptr<webrtc::AudioProcessing> apm{webrtc::AudioProcessingBuilder().Create()};
    const webrtc::StreamConfig stream;
    std::shared_ptr<Reference> reference;
    std::vector<float> render, mic, clean;
    size_t cursor = 0;
    double captureTime = 0;

    explicit PostieAEC(int rate)
        : stream(rate, 1), render(rate/100), mic(rate/100), clean(rate/100) {
        webrtc::AudioProcessing::Config config;
        config.echo_canceller.enabled = true;
        config.echo_canceller.mobile_mode = false;
        config.noise_suppression.enabled = true;
        apm->ApplyConfig(config);
    }

    void process() {
        const auto ref = std::atomic_load(&reference);
        // Supply the reference 40 ms ahead of the corresponding mic frame so
        // AEC3 can estimate the room delay even with scheduling jitter.
        constexpr int lead = 40;
        std::fill(render.begin(), render.end(), 0);
        if (ref) {
            auto index = std::llround((captureTime - ref->start + lead * 0.001) * stream.sample_rate_hz());
            for (float &value : render) {
                if (index >= 0 && size_t(index) < ref->pcm.size()) value = ref->pcm[index];
                ++index;
            }
        }
        float *speaker = render.data(), *in = mic.data(), *out = clean.data();
        apm->set_stream_delay_ms(lead);
        if (apm->ProcessReverseStream(&speaker, stream, stream, &speaker) ||
            apm->ProcessStream(&in, stream, stream, &out)) {
            clean = mic;
        }
    }
};

PostieAEC *postie_aec_create(int rate) {
    if (rate < 8000 || rate > 96000 || rate % 100) return nullptr;
    return new PostieAEC(rate);
}
void postie_aec_destroy(PostieAEC *aec) { delete aec; }

void postie_aec_render(PostieAEC *aec, const float *samples, int count, int rate, double start) {
    if (!aec || count < 1 || rate < 1) return;
    auto ref = std::make_shared<Reference>();
    ref->start = start;
    const double ratio = double(rate) / aec->stream.sample_rate_hz();
    ref->pcm.resize(size_t(count / ratio));
    for (size_t i = 0; i < ref->pcm.size(); ++i) {
        const double position = i * ratio;
        const int j = int(position);
        ref->pcm[i] = samples[j] + (samples[std::min(j + 1, count - 1)] - samples[j]) * (position - j);
    }
    std::atomic_store(&aec->reference, std::move(ref));
}

void postie_aec_cancel(PostieAEC *aec) {
    if (aec) std::atomic_store(&aec->reference, std::shared_ptr<Reference>());
}

void postie_aec_capture(PostieAEC *aec, float *samples, int count, double start) {
    if (!aec) return;
    for (int i = 0; i < count; ++i) {
        const auto k = aec->cursor;
        if (k == 0) aec->captureTime = start + double(i) / aec->stream.sample_rate_hz();
        aec->mic[k] = samples[i];
        samples[i] = aec->clean[k];
        if (++aec->cursor == aec->mic.size()) {
            aec->process();
            aec->cursor = 0;
        }
    }
}
