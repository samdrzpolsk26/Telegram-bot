# systemd deployment

Expected layout on the private server:

```bash
/opt/telegram-ai-bot
/etc/telegram-ai-bot/bot.env
```

Install:

```bash
sudo useradd --system --home /opt/telegram-ai-bot --shell /usr/sbin/nologin telegrambot
sudo mkdir -p /opt/telegram-ai-bot /etc/telegram-ai-bot
sudo chown -R telegrambot:telegrambot /opt/telegram-ai-bot
sudo chmod 750 /opt/telegram-ai-bot
sudo chmod 700 /etc/telegram-ai-bot
sudo cp deploy/systemd/*.service deploy/systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-ai-bot.service
sudo systemctl enable --now telegram-ai-ingest.timer
```

Keep `/etc/telegram-ai-bot/bot.env` owned by root and readable by the bot group only:

```bash
sudo chown root:telegrambot /etc/telegram-ai-bot/bot.env
sudo chmod 640 /etc/telegram-ai-bot/bot.env
```
