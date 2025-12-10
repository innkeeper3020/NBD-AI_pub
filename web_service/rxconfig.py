import reflex as rx

config = rx.Config(
    app_name="project",
    api_url="https://yourdomain.com",
    cors_allowed_origins=["*"],
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
    ]
)