import os
import asyncio
import logging

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from openai import AsyncOpenAI


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("Не найден TELEGRAM_BOT_TOKEN")

if not OPENROUTER_API_KEY:
    raise RuntimeError("Не найден OPENROUTER_API_KEY")


bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY
)

user_contexts = {}

SYSTEM_PROMPT = {
    "role": "system",
    "content": "Ты полезный Telegram AI-бот. Отвечай понятно, дружелюбно и по делу."
}


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_contexts[message.from_user.id] = [SYSTEM_PROMPT]

    await message.answer(
        "Привет! Я AI-бот.\n\n"
        "Напиши мне сообщение, и я отвечу с учетом контекста диалога."
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "Команды:\n"
        "/start - начать заново\n"
        "/clear - очистить контекст\n"
        "/help - помощь\n\n"
        "Можно просто отправить любое сообщение."
    )


@dp.message(Command("clear"))
async def cmd_clear(message: types.Message):
    user_contexts[message.from_user.id] = [SYSTEM_PROMPT]
    await message.answer("Контекст диалога очищен.")


@dp.message()
async def handle_message(message: types.Message):
    user_id = message.from_user.id
    user_text = message.text

    if not user_text:
        await message.answer("Пока я умею отвечать только на текстовые сообщения.")
        return

    if user_id not in user_contexts:
        user_contexts[user_id] = [SYSTEM_PROMPT]

    user_contexts[user_id].append({
        "role": "user",
        "content": user_text
    })

    user_contexts[user_id] = [SYSTEM_PROMPT] + user_contexts[user_id][-10:]

    await bot.send_chat_action(message.chat.id, "typing")

    try:
        response = await client.chat.completions.create(
            model="openai/gpt-oss-120b:free",
            messages=user_contexts[user_id],
            max_tokens=1000,
            temperature=0.7
        )

        ai_response = response.choices[0].message.content

        user_contexts[user_id].append({
            "role": "assistant",
            "content": ai_response
        })

        for i in range(0, len(ai_response), 4096):
            chunk = ai_response[i:i + 4096]
            if chunk.strip():
                await message.answer(chunk)

    except Exception as e:
        logging.exception("Ошибка при обработке сообщения")
        await message.answer(
            f"Произошла ошибка: {type(e).__name__}. Попробуйте позже."
        )


async def main():
    logging.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())