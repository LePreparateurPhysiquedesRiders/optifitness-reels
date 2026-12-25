import sys, time, torch, soundfile as sf
from omnivoice import OmniVoice, OmniVoiceGenerationConfig
torch.set_num_threads(2)
m=OmniVoice.from_pretrained('k2-fsa/OmniVoice',device_map='cpu',dtype=torch.float32,load_asr=False)
txt=open(sys.argv[1]).read().strip()
cfg=OmniVoiceGenerationConfig(num_step=32,guidance_scale=2.0,denoise=True,preprocess_prompt=True,postprocess_output=True)
t=time.time()
a=m.generate(text=txt,language='French',generation_config=cfg,instruct='Male, Young Adult, Moderate Pitch',speed=float(sys.argv[3]) if len(sys.argv)>3 else 1.0)
print('gen',round(time.time()-t),'s',flush=True)
sf.write(sys.argv[2],a[0],m.sampling_rate)
