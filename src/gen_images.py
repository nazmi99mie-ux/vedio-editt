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
 "elder_kopiah": "an elderly Malay man with white beard wearing a white kopiah skullcap that fully covers his head and a long sleeve white baju melayu, sitting peacefully in a simple wooden village surau, warm golden sunlight through the window, side view",
 "quran_man":    "an elderly Malay man wearing a white kopiah skullcap covering his head and long sleeve white baju melayu, sitting cross-legged reading a book placed on a wooden rehal stand on the floor of a surau, warm lamp light, book out of focus",
 "quran_woman":  "an elderly Malay Muslim woman wearing a loose white telekung prayer garment that completely covers her head, hair, neck and body, only her face and hands visible, no hair visible, reading a book on a wooden rehal stand, warm lamp light, modest, surau interior",
 "prayer_kopiah":"silhouette of an elderly man wearing a white kopiah skullcap and long white jubah sitting on a prayer mat facing a large window at sunrise, golden light, mist outside, peaceful, wide shot",
 "dua_palms":    "close-up of two elderly open hands with palms facing up held side by side in Muslim doa supplication, long white sleeves covering the arms, no face visible, warm golden light from above, dust particles, dark background",
 "halaqah_women":"a group of elderly Malay Muslim women all wearing loose white telekung prayer garments completely covering head, hair and neck, only faces visible, sitting in a circle on a carpet in a village surau studying books together, soft morning light, wide shot, modest",
 "elder_window": "an elderly Malay Muslim woman wearing a loose white telekung completely covering her head, hair and neck, only her face visible, sitting peacefully by a wooden window in a village surau, warm golden sunlight, side view, modest",
 "kitab_surau":  "a stack of old religious kitab books and an open book on a wooden rehal stand with prayer beads on a red carpet inside an empty wooden village surau, warm morning sunlight through windows, no people",
 "telekung_sujud":"an elderly Muslim woman wearing a loose white telekung prayer garment completely covering her whole body and head, performing sujud prostration on a prayer mat, side view, sunrise light through a large window, peaceful, modest",
 "quran_woman2": "an elderly Malay Muslim woman wearing a white telekung with a tight lace band across her forehead, her hair completely hidden, head neck and body fully covered, only face and hands visible, reading a book on a wooden rehal stand in a surau, warm lamp light, modest",
 "brick_hands":  "close-up of a hand placing a red clay brick on a wall under construction, golden sunset backlight, lens flare",
 "jannah_path":  "a serene path leading through a lush green garden with a flowing clear river, flowers and tall trees, soft golden clouds and glowing light at the horizon, heavenly, ethereal",
}
names = sys.argv[2:] or list(PROMPTS)
out = sys.argv[1]
pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sdxl-turbo", torch_dtype=torch.float32)
for n in names:
    for seed in [int(x) for x in os.environ.get('SEEDS','1 7').split()]:
        p = f"{out}/{n}_{seed}.png"
        if os.path.exists(p): continue
        t = time.time()
        img = pipe(PROMPTS[n] + STYLE, num_inference_steps=4, guidance_scale=0.0, width=576, height=1024,
                   generator=torch.Generator().manual_seed(seed)).images[0]
        img.save(p); print(n, seed, "%.0fs" % (time.time() - t), flush=True)
