import os
import asyncio
from typing import Optional, AsyncGenerator, Union, List

import replicate

from config import REPLICATE_TOKEN


async def claude_replicate(
    user_prompt: str,
    system_prompt: str,
    *,
    model: str = "anthropic/claude-3.7-sonnet",
    version: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.7,
    top_p: float = 0.9,
    stream: bool = False,
) -> Union[str, AsyncGenerator[str, None]]:

    client = replicate.Client(REPLICATE_TOKEN) 
    def _run_prediction():
        return client.run(
            ref="anthropic/claude-3.7-sonnet",
            input={
                "prompt": user_prompt,
                "system_prompt": system_prompt,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "top_p": top_p,
                "stream": stream,
            },
        )

    loop = asyncio.get_running_loop()

    if not stream:
        # Blocking call in executor and return final string.
        try:
            result = await loop.run_in_executor(None, _run_prediction)
            final_result = "".join(result).strip()
            return final_result
        except Exception as e:
            raise


    # For streaming we need to iterate over the synchronous iterator
    try:
        iterator = await loop.run_in_executor(None, _run_prediction)
    except Exception as e:
        raise

    async def _async_gen():
        for token in iterator:
            yield token

    return _async_gen()


# --- CLI demo ---------------------------------------------------------------
# if __name__ == "__main__":

#     async def _demo():
#         reply = await claude_replicate(
# , 
#             "Я лежу на крыше бвм"
#         )
#         print(reply)

#     asyncio.run(_demo())
