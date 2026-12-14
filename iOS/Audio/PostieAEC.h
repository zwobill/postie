#ifndef POSTIE_AEC_H
#define POSTIE_AEC_H
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct PostieAEC PostieAEC;
PostieAEC *postie_aec_create(int sampleRate);
void postie_aec_destroy(PostieAEC *aec);
// The reference is mono PCM. Both timestamps use the Core Audio host time base.
void postie_aec_render(PostieAEC *aec, const float *samples, int count, int rate, double start);
void postie_aec_cancel(PostieAEC *aec);
void postie_aec_capture(PostieAEC *aec, float *samples, int count, double start);

#ifdef __cplusplus
}
#endif
#endif
