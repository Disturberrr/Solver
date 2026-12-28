import { config } from './config.js';
import { createApp } from './app.js';

const app = await createApp();
await app.listen(config.port, '0.0.0.0');
console.log(`API: http://localhost:${config.port}/v1/health`);
