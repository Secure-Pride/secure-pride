import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { COMMANDS } from './pride-locks-commands';

const readme = readFileSync(new URL('../../../packages/pride-locks/README.md', import.meta.url), 'utf8');
describe('pride-locks commands', () => {
  for (const [name, command] of Object.entries(COMMANDS)) {
    it(`${name} matches the README`, () => expect(readme).toContain(command));
  }
});
