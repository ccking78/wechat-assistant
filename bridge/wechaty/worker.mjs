// Private stdio protocol. Never log QR/session data or raw WeChat messages.
import readline from 'node:readline';
import { randomUUID } from 'node:crypto';
const write = process.stdout.write.bind(process.stdout);
const emit = data => write(JSON.stringify(data) + '\n');
console.log = console.info = console.warn = console.error = () => {};
process.env.WECHATY_LOG = 'silent';
process.env.WECHATY_PUPPET = 'wechaty-puppet-wechat4u';

let bot, textType, activatedAt = Infinity, account = '', session = '', roomId = '', allowed = false, ready = false;
const current = () => Boolean(account && bot?.isLoggedIn && bot.puppet.currentUserId === account);
const clear = () => { allowed = false; activatedAt = Infinity; roomId = ''; ready = false; };
const offline = () => { clear(); account = ''; session = ''; emit({ event: 'offline' }); };

async function initialize() {
  const { WechatyBuilder } = await import('wechaty');
  const { MemoryCard } = await import('memory-card');
  const { types } = await import('wechaty-puppet');
  textType = types.Message.Text;
  const memory = new MemoryCard({ storageOptions: { type: 'nop' } });
  await memory.load();
  bot = WechatyBuilder.build({ name: 'local-web-group-bot', memory, puppet: 'wechaty-puppet-wechat4u' });
  bot.on('scan', (qr, status) => {
    clear(); account = ''; session = '';
    emit({ event: 'scan', qr, status });
  });
  bot.on('login', user => {
    clear(); account = user.id; session = randomUUID();
    emit({ event: 'profile', account, session, name: user.name(), ready: false });
  });
  bot.on('ready', () => {
    if (!current()) return offline();
    ready = true;
    emit({ event: 'profile', account, session, name: bot.currentUser.name(), ready: true });
  });
  bot.on('logout', offline);
  bot.on('error', () => { offline(); emit({ event: 'error', code: 'channel_error' }); });
  bot.on('message', async message => {
    try {
      const room = message.room();
      if (!allowed || !ready || !current() || !room || room.id !== roomId || message.self() || message.type() !== textType) return;
      const text = message.text();
      const timestamp = message.date().getTime() / 1000;
      const sender = message.talker().id;
      if (!sender || sender === account || !text.trim() || text.length > 2000 || timestamp < activatedAt || Math.abs(Date.now()/1000 - timestamp) > 120) return;
      // This adapter intentionally makes no claim about native @ evidence.
      emit({ event: 'message', account, session, room: room.id, sender,
        id: message.id, timestamp, text });
    } catch { /* Missing identity or malformed event: ignore without reading other chats. */ }
  });
}

async function command(cmd) {
  if (cmd.op === 'start') { await initialize(); void bot.start().catch(() => emit({event:'error',code:'start_failed'})); return {}; }
  if (cmd.op === 'disable') { allowed = false; activatedAt = Infinity; return {}; }
  if (cmd.op === 'stop') { offline(); if(bot) await bot.stop(); return {}; }
  if (!current() || !ready || cmd.session !== session) throw Error('offline');
  if (cmd.op === 'bind') {
    allowed = false; roomId = '';
    const rooms = await bot.Room.findAll({ topic: cmd.name });
    const exact = [];
    for (const room of rooms) if (await room.topic() === cmd.name) exact.push(room);
    if (exact.length !== 1 || !current() || cmd.session !== session) throw Error('group_not_unique');
    roomId = exact[0].id;
    return { room: roomId, name: cmd.name, account, session };
  }
  if (cmd.op === 'enable') {
    if (!roomId || roomId !== cmd.room || cmd.account !== account) throw Error('scope_mismatch');
    activatedAt = Math.floor(Date.now()/1000); allowed = true; return {};
  }
  if (cmd.op === 'send') {
    if (!allowed || !roomId || roomId !== cmd.room || cmd.account !== account || typeof cmd.text !== 'string' || !cmd.text.trim() || cmd.text.length > 1000) throw Error('scope_mismatch');
    const room = bot.Room.load(roomId);
    // One submission only. An ambiguous transport result is never retried.
    await room.say(cmd.text);
    return { submitted: true };
  }
  throw Error('invalid_command');
}

const lines = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
lines.on('line', async line => {
  let cmd;
  try {
    if (line.length > 16000) return;
    cmd = JSON.parse(line);
    const result = await command(cmd);
    emit({ reply: cmd.id, ok: true, result });
  } catch (error) {
    const code = ['offline','group_not_unique','scope_mismatch','invalid_command'].includes(error.message) ? error.message : 'operation_failed';
    emit({ reply: cmd?.id, ok: false, code });
  }
});
lines.on('close', () => { offline(); process.exit(0); });
process.on('uncaughtException', () => { emit({event:'error',code:'worker_failed'}); process.exit(1); });
process.on('unhandledRejection', () => { emit({event:'error',code:'worker_failed'}); process.exit(1); });
setInterval(() => emit({event:'heartbeat', session, online:current(), ready}), 5000).unref();
emit({event:'started'});
