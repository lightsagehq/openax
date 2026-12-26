require('http').createServer((q, r) => r.end(process.env.DATABASE_URL ? 'db configured' : 'no db')).listen(3000);
