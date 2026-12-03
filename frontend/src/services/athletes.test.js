import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import api, { athletes as legacyAthletes, teams as legacyTeams } from './api.js';
import { athletes, teams } from './athletes.js';

const originalAdapter = api.defaults.adapter;
const originalLocalStorage = globalThis.localStorage;
const requests = [];

before(() => {
  globalThis.localStorage = { getItem: () => 'test-token' };
  api.defaults.adapter = async (config) => {
    requests.push(config);
    return { data: {}, status: 200, statusText: 'OK', headers: {}, config };
  };
});

after(() => {
  api.defaults.adapter = originalAdapter;
  if (originalLocalStorage === undefined) {
    delete globalThis.localStorage;
  } else {
    globalThis.localStorage = originalLocalStorage;
  }
});

test('athlete and team collection calls use canonical authenticated URLs', async () => {
  for (const service of [athletes, legacyAthletes]) {
    await service.getAll();
    await service.getAll({ team_id: 'team-one' });
    await service.create({ name: 'Example' });
  }
  for (const service of [teams, legacyTeams]) {
    await service.getAll();
    await service.create({ name: 'Example' });
  }

  assert.deepEqual(requests.map(({ method, url }) => [method, url]), [
    ['get', '/athletes/'],
    ['get', '/athletes/?team_id=team-one'],
    ['post', '/athletes/'],
    ['get', '/athletes/'],
    ['get', '/athletes/?team_id=team-one'],
    ['post', '/athletes/'],
    ['get', '/teams/'],
    ['post', '/teams/'],
    ['get', '/teams/'],
    ['post', '/teams/'],
  ]);
  for (const request of requests) {
    assert.equal(request.headers.Authorization, 'Bearer test-token');
  }
});
