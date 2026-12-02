async def on_startup(bot: Bot):
    if WEBHOOK_URL:
        await bot.set_webhook(WEBHOOK_URL)
        print(f"Webhook set to {WEBHOOK_URL}")
    else:
        print("WEBHOOK_URL not set")

def main():
    print(f"Starting webhook bot on port {PORT}...")
    app = web.Application()
    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
    )
    webhook_requests_handler.register(app, path=WEBHOOK_PATH)
    
    # Register startup hook
    async def startup(_app):
        await on_startup(bot)
    app.on_startup.append(startup)
    
    setup_application(app, dp, bot=bot)
    
    # Health check for Render
    async def health(request):
        return web.Response(text="ok")
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    
    web.run_app(app, host="0.0.0.0", port=PORT)

if __name__ == "__main__":
    main()
