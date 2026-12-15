from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any, Tuple
import httpx

class BaseEngine(ABC):
    @abstractmethod
    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        keep_alive: Optional[str] = None,
        temperature: float = 0.2
    ) -> str:
        pass


class OllamaEngine(BaseEngine):
    def __init__(self, base_url: str = "http://localhost:11434", timeout_sec: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout_sec

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        keep_alive: Optional[str] = "5m",
        temperature: float = 0.2
    ) -> str:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature
            }
        }
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data.get("message", {}).get("content", "")
        except httpx.ConnectError as exc:
            raise ConnectionError(
                f"SOURCE_UNAVAILABLE: Unable to connect to Ollama daemon at {self.base_url}. "
                "Ensure Ollama is running and the model is pulled."
            ) from exc


class OpenAIEngine(BaseEngine):
    def __init__(self, base_url: str = "http://localhost:8000/v1", api_key: str = "local", timeout_sec: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout_sec

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        keep_alive: Optional[str] = None,
        temperature: float = 0.2
    ) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except httpx.ConnectError as exc:
            raise ConnectionError(
                f"SOURCE_UNAVAILABLE: Unable to connect to OpenAI-compatible endpoint at {self.base_url}."
            ) from exc


class HuggingFaceEngine(BaseEngine):
    def __init__(self, device: Optional[str] = None, force_use_cache: Optional[bool] = None, dtype: str = "fp32"):
        if dtype not in ("fp32", "fp16"):
            raise ValueError(f"Unsupported dtype '{dtype}'. Choose 'fp32' or 'fp16'.")
        self.device = device
        self.force_use_cache = force_use_cache
        self.dtype = dtype
        self._models: Dict[str, Any] = {}
        self._tokenizers: Dict[str, Any] = {}
        import torch
        import os
        # Allocate 100% full CPU resources of the laptop
        cpu_threads = os.cpu_count() or 12
        torch.set_num_threads(cpu_threads)

    @staticmethod
    def _prepare_remote_code_environment():
        """Ensure tokenmonster, tempfile, and legacy transformers remote-code compat are prepared."""
        import builtins
        import sys
        import tempfile
        builtins.tempfile = tempfile
        try:
            import tokenmonster
            sys.modules["tokenmonster"] = tokenmonster
            builtins.tokenmonster = tokenmonster
        except ImportError:
            pass
        from transformers import PreTrainedModel
        if hasattr(PreTrainedModel, "_finalize_model_loading") and not getattr(PreTrainedModel, "_codraft_finalize_patched", False):
            _orig_finalize = PreTrainedModel._finalize_model_loading

            @staticmethod
            def _compat_finalize(model, load_config, loading_info):
                if not hasattr(model, "all_tied_weights_keys"):
                    model.all_tied_weights_keys = model.get_expanded_tied_weights_keys(all_submodels=False)
                for attr in (
                    "_keys_to_ignore_on_load_unexpected",
                    "_keys_to_ignore_on_load_missing",
                    "_keys_to_ignore_on_save",
                    "_keep_in_fp32_modules",
                    "_keep_in_fp32_modules_strict",
                    "_no_split_modules",
                    "_skip_keys_device_placement",
                ):
                    val = getattr(model, attr, None)
                    if not isinstance(val, set):
                        setattr(model, attr, set(val or []))
                return _orig_finalize(model, load_config, loading_info)

            PreTrainedModel._finalize_model_loading = _compat_finalize
            PreTrainedModel._codraft_finalize_patched = True

    @staticmethod
    def _restore_nonpersistent_buffers(model: Any) -> None:
        """Recompute non-persistent relative position buffers (e.g. GPT-BERT) after meta-device loading."""
        import torch
        for mod in model.modules():
            if hasattr(mod, "position_indices") and hasattr(mod, "make_log_bucket_position") and hasattr(mod, "config"):
                max_pos = int(mod.config.max_position_embeddings)
                bucket_size = int(mod.config.position_bucket_size)
                pos_idx = (
                    torch.arange(max_pos, dtype=torch.long).unsqueeze(1)
                    - torch.arange(max_pos, dtype=torch.long).unsqueeze(0)
                )
                pos_idx = mod.make_log_bucket_position(pos_idx, bucket_size, max_pos)
                mod.position_indices = (bucket_size - 1 + pos_idx).to(mod.position_indices.device)

    def _load_model(self, model_id: str):
        if model_id in self._models:
            return self._models[model_id], self._tokenizers[model_id]

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self._prepare_remote_code_environment()

        target_device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")

        try:
            tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token

            torch_dtype = torch.float16 if (self.dtype == "fp16" and target_device != "cpu") else torch.float32
            model = AutoModelForCausalLM.from_pretrained(
                model_id,
                trust_remote_code=True,
            ).to(device=target_device, dtype=torch_dtype)
            if not hasattr(model, "generate"):
                from transformers import GenerationMixin
                model.__class__ = type(model.__class__.__name__, (model.__class__, GenerationMixin), {})
            self._restore_nonpersistent_buffers(model)
            model.eval()

            self._models[model_id] = model
            self._tokenizers[model_id] = tokenizer
            return model, tokenizer
        except Exception as exc:
            raise ConnectionError(
                f"SOURCE_UNAVAILABLE: Failed to load Hugging Face model '{model_id}': {exc}"
            ) from exc

    @staticmethod
    def _get_max_pos(hf_model: Any, default: int = 1024) -> int:
        cfg = getattr(hf_model, "config", None)
        return int(
            getattr(cfg, "max_position_embeddings", None)
            or getattr(cfg, "max_sequence_length", None)
            or getattr(cfg, "n_positions", None)
            or default
        )

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        keep_alive: Optional[str] = None,
        temperature: float = 0.2,
        max_new_tokens: int = 48
    ) -> str:
        import torch

        hf_model, tokenizer = self._load_model(model)
        target_device = next(hf_model.parameters()).device

        prompt_parts = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "").strip()
            if role == "system":
                prompt_parts.append(f"Instruction:\n{content}")
            elif role == "user":
                prompt_parts.append(f"Input:\n{content}")
            else:
                prompt_parts.append(f"Response:\n{content}")
        prompt_parts.append("Response:\n")
        prompt = "\n\n".join(prompt_parts)

        cfg = getattr(hf_model, "config", None)
        max_pos = self._get_max_pos(hf_model, default=1024)
        safe_max_length = max(64, min(1024, max_pos - max_new_tokens))
        inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=safe_max_length)
        # Some custom tokenizers (e.g., TokenMonsterTokenizer) append eos_token_id in build_inputs_with_special_tokens,
        # which terminates causal generation immediately unless stripped from the prompt.
        if (
            tokenizer.eos_token_id is not None
            and inputs["input_ids"].shape[1] > 1
            and int(inputs["input_ids"][0, -1].item()) == int(tokenizer.eos_token_id)
        ):
            inputs["input_ids"] = inputs["input_ids"][:, :-1]
            if "attention_mask" in inputs:
                inputs["attention_mask"] = inputs["attention_mask"][:, :-1]
        inputs = inputs.to(target_device)

        # Disable KV caching only for GPT-BERT models (hyphenated HF IDs or config.model_type)
        model_type = getattr(cfg, "model_type", "").lower()
        arch_name = hf_model.__class__.__name__.lower()
        supports_kv_cache = (
            "gpt_bert" not in model_type
            and "gptbert" not in arch_name
            and "gpt-bert" not in model.lower()
            and "gpt_bert" not in model.lower()
        )
        use_cache = self.force_use_cache if self.force_use_cache is not None else supports_kv_cache

        do_sample = temperature > 0.05
        gen_kwargs: Dict[str, Any] = {
            "max_new_tokens": max_new_tokens,
            "do_sample": do_sample,
            "repetition_penalty": 1.2,
            "use_cache": use_cache,
            "pad_token_id": tokenizer.pad_token_id,
            "eos_token_id": tokenizer.eos_token_id,
        }
        if do_sample:
            gen_kwargs["temperature"] = temperature

        with torch.no_grad():
            output_tokens = hf_model.generate(**inputs, **gen_kwargs)
        if target_device.type == "cuda":
            torch.cuda.synchronize(target_device)

        gen_tokens = output_tokens[0][inputs.input_ids.shape[1]:]
        return tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()

    def compute_log_likelihood(self, model: str, context: str, continuation: str) -> float:
        import torch
        import torch.nn.functional as F

        hf_model, tokenizer = self._load_model(model)
        target_device = next(hf_model.parameters()).device

        full_text = context + continuation
        ctx_tokens = tokenizer.encode(context, add_special_tokens=False)
        full_tokens = tokenizer.encode(full_text, add_special_tokens=False)

        prefix_len = 0
        while prefix_len < len(ctx_tokens) and prefix_len < len(full_tokens) and ctx_tokens[prefix_len] == full_tokens[prefix_len]:
            prefix_len += 1

        if prefix_len >= len(full_tokens):
            return -9999.0

        safe_max = min(1024, self._get_max_pos(hf_model, default=1024))
        if len(full_tokens) > safe_max:
            drop = len(full_tokens) - safe_max
            full_tokens = full_tokens[drop:]
            prefix_len = max(0, prefix_len - drop)

        input_ids = torch.tensor([full_tokens], dtype=torch.long, device=target_device)
        with torch.no_grad():
            outputs = hf_model(input_ids)
            logits = outputs[0] if isinstance(outputs, tuple) else outputs.logits
        if target_device.type == "cuda":
            torch.cuda.synchronize(target_device)

        shift_logits = logits[0, :-1, :]
        shift_labels = input_ids[0, 1:]
        log_probs = F.log_softmax(shift_logits, dim=-1)

        start_idx = max(0, prefix_len - 1)
        end_idx = len(full_tokens) - 1

        cont_log_probs = log_probs[start_idx:end_idx]
        cont_labels = shift_labels[start_idx:end_idx]

        token_log_probs = cont_log_probs.gather(1, cont_labels.unsqueeze(1)).squeeze(1)
        return float(token_log_probs.sum().item())

    def compute_text_loss_and_bpb(self, model: str, text: str, max_ctx: int = 1024) -> Tuple[float, float, float]:
        import math
        import torch

        hf_model, tokenizer = self._load_model(model)
        target_device = next(hf_model.parameters()).device

        safe_max = min(max_ctx, self._get_max_pos(hf_model, default=max_ctx))
        tokens = tokenizer.encode(text, add_special_tokens=False)[:safe_max]
        if len(tokens) < 2:
            return (0.0, 0.0, 0.0)

        num_bytes = len(text.encode("utf-8"))
        input_ids = torch.tensor([tokens], dtype=torch.long, device=target_device)
        with torch.no_grad():
            outputs = hf_model(input_ids)
            logits = outputs[0] if isinstance(outputs, tuple) else outputs.logits
            shift_logits = logits[..., :-1, :].contiguous()
            shift_labels = input_ids[..., 1:].contiguous()
            loss_fct = torch.nn.CrossEntropyLoss()
            loss_nats = float(loss_fct(shift_logits.view(-1, shift_logits.size(-1)), shift_labels.view(-1)).item())
        if target_device.type == "cuda":
            torch.cuda.synchronize(target_device)

        ppl = float(math.exp(min(loss_nats, 100.0)))
        bpb = float((loss_nats / math.log(2.0)) * (len(tokens) / max(1, num_bytes)))
        return (round(loss_nats, 4), round(ppl, 2), round(bpb, 4))
