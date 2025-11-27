import requests
import time
import os
import argparse
import base64
import math
from datetime import datetime

MODELS = {
    "pro": {
        "endpoint": "/v1/flux-2-pro",
        "price": 0.03,
        "description": (
            " The first generated megapixel is charged $0.03.\n"
            " Each subsequent megapixel is charged $0.015.\n"
            " For pricing, resolution is always rounded up to the next megapixel,\n"
            " separately for each reference image and for the generated image.\n"
            "  - 1 megapixel is counted as 1024x1024 pixels\n"
            "  - For multiple reference images, each reference image is counted as 1 megapixel\n"
            "  - images exceeding 4 megapixels are resized to 4 mp"
        ),
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": False,
        "supports_mask": False
    },
    "flex": {
        "endpoint": "/v1/flux-2-flex",
        "price": 0.06,
        "description": (
            "We charge $0.06 for each megapixel on both the reference images and the generated image.\n"
            "for pricing, resolution is always rounded up to the next megapixel, separately for each reference image and for the generated image.\n"
            " - For multiple reference images, each reference image is counted as 1 megapixel\n"
            " - images exceeding 4 megapixels are resized to 4 mp"
        ),
        "required": [],
        "supports_steps": True,
        "supports_guidance": True,
        "supports_raw": False,
        "supports_image": False,
        "supports_mask": False
    },
    "pro-1.0": {
        "endpoint": "/v1/flux-pro",
        "price": 0.05,
        "description": "Our original pro model.",
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": False,
        "supports_mask": False
    },
    "pro-1.0-fill": {
        "endpoint": "/v1/flux-pro-1.0-fill",
        "price": 0.05,
        "description": "State-of-the-art inpainting and outpainting. Modify an image given a text prompt and a binary mask.",
        "required": ["mask_image"],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": True,
        "supports_mask": True
    },
    "pro-1.1-ultra": {
        "endpoint": "/v1/flux-pro-1.1-ultra",
        "price": 0.06,
        "description": "Our best model for photo-realistic images at 2k resolution, with a 'raw' option for extra realism.",
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": True,
        "supports_image": False,
        "supports_mask": False
    },
    "flux-pro-1.1": {
        "endpoint": "/v1/flux-pro-1.1",
        "price": 0.06,
        "description": "Our best and most efficient model for large-scale image generation workloads.",
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": False,
        "supports_mask": False
    },
    "kontext-pro": {
        "endpoint": "/v1/flux-kontext-pro",
        "price": 0.04,
        "description": (
            "A unified model delivering local editing, generative modifications, and "
            "text-to-image generation in FLUX.1 quality.\n"
            "Processes text and image inputs for precise regional edits or full scene "
            "transformations at breakthrough speeds,\n"
            "pioneering iterative workflows that maintain character consistency across "
            "multiple editing turns."
        ),
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": True,
        "supports_mask": False
    },
    "kontext-max": {
        "endpoint": "/v1/flux-kontext-max",
        "price": 0.08,
        "description": "Our new premium model brings maximum performance across all aspects – greatly improved prompt adherence and typography generation meet premium consistency for editing without compromise on speed.",
        "required": [],
        "supports_steps": False,
        "supports_guidance": False,
        "supports_raw": False,
        "supports_image": True,
        "supports_mask": False
    }
}

def calculate_megapixels(width, height):
    mp = (width * height) / (1024 * 1024)
    return math.ceil(mp)

def estimate_cost(model_config, width, height, has_ref_image=False):
    mp = min(calculate_megapixels(width, height), 4)
    
    if model_config["price"] == 0.03:
        cost = 0.03 + (mp - 1) * 0.015
    elif model_config["price"] == 0.06 and "flex" in model_config["endpoint"]:
        cost = mp * 0.06
        if has_ref_image:
            cost += 0.06
    else:
        cost = model_config["price"]
    
    return cost, mp

def print_models():
    for model_key, model_info in MODELS.items():
        print(f"\nKEY: {model_key}")
        print(f"  Endpoint: {model_info['endpoint']}")
        print(f"  Price: ${model_info['price']:.2f} per image")
        print(f"  Description: {model_info['description']}")
    print("\n" + "="*80 + "\n")

def load_image_to_base64(image_path):
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode()

def generate_image(api_key, model, prompt, width, height, seed=None, safety_tolerance=4, output_format="jpeg", steps=None, guidance=None, mask_image=None, image=None, raw=None):
    if model not in MODELS:
        print(f"Error: tf is this model? '{model}'")
        print("Use --help-models to see available models")
        return None
    
    model_cfg = MODELS[model]
    endpoint = f"https://api.bfl.ai{model_cfg['endpoint']}"
    
    for req in model_cfg["required"]:
        if req == "mask_image" and not mask_image:
            print(f"Error: {model} requires --mask-image parameter")
            return None
    
    payload = {
        "prompt": prompt,
        "width": width,
        "height": height,
        "safety_tolerance": safety_tolerance,
        "output_format": output_format
    }
    
    if seed:
        payload["seed"] = seed
    
    if model_cfg["supports_steps"] and steps:
        payload["steps"] = steps or 50
    
    if model_cfg["supports_guidance"] and guidance:
        payload["guidance"] = guidance or 4.5
    
    if model_cfg["supports_raw"] and raw is not None:
        payload["raw"] = raw
    
    has_ref_image = False
    if model_cfg["supports_image"] and image:
        try:
            payload["image"] = load_image_to_base64(image)
            has_ref_image = True
        except FileNotFoundError:
            print(f"Error: Image file not found: {image}")
            return None
        except Exception as e:
            print(f"Error loading image: {e}")
            return None
    
    if model_cfg["supports_mask"] and mask_image:
        try:
            payload["mask_image"] = load_image_to_base64(mask_image)
        except FileNotFoundError:
            print(f"Error: Mask image file not found: {mask_image}")
            return None
        except Exception as e:
            print(f"Error loading mask image: {e}")
            return None
    
    estimated_cost, mp = estimate_cost(model_cfg, width, height, has_ref_image)
    
    print(f"Generating image with {model}...")
    print(f"Endpoint: {endpoint}")
    print(f"Prompt: {prompt}")
    print(f"Size: {width}x{height} ({mp} MP)")
    print(f"Estimated cost: ${estimated_cost:.3f}")
    
    response = requests.post(
        endpoint,
        headers={
            "accept": "application/json",
            "x-key": api_key,
            "Content-Type": "application/json"
        },
        json=payload
    )
    
    if response.status_code != 200:
        print(f"Error: {response.status_code} - {response.text}")
        return None
    
    result = response.json()
    request_id = result["id"]
    polling_url = result["polling_url"]
    cost = result.get("cost", 0)
    
    print(f"Request ID: {request_id}")
    print(f"Cost: {cost} credits")
    
    while True:
        poll_response = requests.get(
            polling_url,
            headers={
                "accept": "application/json",
                "x-key": api_key
            }
        )
        
        poll_result = poll_response.json()
        status = poll_result["status"]
        
        if status == "Ready":
            image_url = poll_result["result"]["sample"]
            print(f"Image ready: {image_url}")
            
            image_data = requests.get(image_url).content
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"flux_{model}_{timestamp}.{output_format}"
            
            with open(filename, "wb") as f:
                f.write(image_data)
            
            print(f"Saved as: {filename}")
            return filename
        elif status == "Failed":
            print(f"Gen failed: {poll_result.get('error', 'Unknown error')}")
            return None
        
        print(".", end="", flush=True)
        time.sleep(0.5)

def main():
    parser = argparse.ArgumentParser(
        description="BLACK FOREST LABORATORY T2I Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Use --help-models to see all available models and descriptions"
    )
    parser.add_argument("--width", type=int, default=1024, help="Image width (multiple of 16)")
    parser.add_argument("--height", type=int, default=1024, help="Image height (multiple of 16)")
    parser.add_argument("-prompt", "--prompt", type=str, help="Text prompt for image generation")
    parser.add_argument("--model", type=str, default="pro", help=f"Model to use: {', '.join(MODELS.keys())}")
    parser.add_argument("--seed", type=int, help="Seed for reproducible results")
    parser.add_argument("--safety", type=int, default=2, choices=range(0, 7), help="Safety tolerance (0-6)")
    parser.add_argument("--format", type=str, choices=["jpeg", "png"], default="jpeg", help="Output format")
    parser.add_argument("--steps", type=int, default=50, help="Inference steps (flex only)")
    parser.add_argument("--guidance", type=float, default=4.5, help="Guidance scale (flex only, 1.5-10)")
    parser.add_argument("--help-models", action="store_true", help="Show all available models and descriptions")
    parser.add_argument("--mask-image", type=str, help="Path to mask image file (pro-1.0-fill only)")
    parser.add_argument("--image", type=str, help="Path to input image file (pro-1.0-fill, kontext models)")
    parser.add_argument("--raw", action="store_true", help="Enable raw mode for extra realism (pro-1.1-ultra only)")
    
    args = parser.parse_args()
    
    if args.help_models:
        print_models()
        return
    
    api_key = os.environ.get("BFL_API_KEY")
    if not api_key:
        print("Error: BFL_API_KEY environment variable not set")
        return
    
    if not args.prompt:
        print("Error: --prompt is required")
        parser.print_help()
        return
    
    generate_image(
        api_key=api_key,
        model=args.model,
        prompt=args.prompt,
        width=args.width,
        height=args.height,
        seed=args.seed,
        safety_tolerance=args.safety,
        output_format=args.format,
        steps=args.steps,
        guidance=args.guidance,
        mask_image=args.mask_image,
        image=args.image,
        raw=args.raw
    )

if __name__ == "__main__":
    main()