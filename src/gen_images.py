"""Generate the AI illustration stills locally with SDXL-Turbo (CPU)."""
import sys, os, time, json, torch
from diffusers import AutoPipelineForText2Image
torch.set_num_threads(os.cpu_count())
STYLE = ", cinematic photograph, 35mm film, shallow depth of field, soft warm natural light, highly detailed, photorealistic, color graded"
PROMPTS = {
 "elder_surau":  "an elderly Malay man with white beard wearing a white kopiah and white baju melayu sitting peacefully in a simple wooden village surau, warm golden sunlight streaming through the window, seen from the side",
 "dua_hands":    "close-up of wrinkled elderly hands raised palms up in prayer, warm golden backlight, dust particles floating in light rays, dark background",
 "quran_elder":  "an elderly Malay woman wearing a white telekung prayer garment reading a holy book on a wooden rehal stand, warm lamp light, cozy surau interior, seen from behind over the shoulder, book out of focus",
 "halaqah":      "a group of elderly Malay men wearing white kopiah sitting in a circle on a carpet inside a village surau, listening to a teacher, soft morning light through windows, wide shot",
 "prayer_sunrise":"silhouette of an elderly man in prayer on a prayer mat facing a large open window at sunrise, golden light, mist outside, peaceful, spiritual, wide shot",
 "pondok_future":"a row of beautiful small single storey white village guesthouses with dark grey roofs surrounded by green trees and a rubber plantation in rural Malaysia, a small surau nearby, golden hour, wide aerial view",
 "quran_light":  "close-up of an old open book on a wooden rehal stand, pages glowing in warm light rays, extreme shallow depth of field, bokeh, dark background, sacred atmosphere",
 "dua_open":     "close-up of an elderly Malay man in white baju melayu making doa supplication, both open palms cupped side by side facing upward toward the face, hands apart not touching, warm golden window light, dust in light rays, face out of focus",
 "brick_hands":  "close-up of a hand placing a red clay brick on a wall under construction, golden sunset backlight, lens flare",
 "jannah_path":  "a serene path leading through a lush green garden with a flowing clear river, flowers and tall trees, soft golden clouds and glowing light at the horizon, heavenly, ethereal",
}
names = sys.argv[2:] or list(PROMPTS)
out = sys.argv[1]
pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sdxl-turbo", torch_dtype=torch.float32)
for n in names:
    for seed in (1, 7):
        p = f"{out}/{n}_{seed}.png"
        if os.path.exists(p): continue
        t = time.time()
        img = pipe(PROMPTS[n] + STYLE, num_inference_steps=4, guidance_scale=0.0, width=576, height=1024,
                   generator=torch.Generator().manual_seed(seed)).images[0]
        img.save(p); print(n, seed, "%.0fs" % (time.time() - t), flush=True)
