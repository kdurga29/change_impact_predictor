import {test, expect} from '@playwright/test';

test.use({storageState: undefined});

test('create a Kinde browser state after manual provider authentication', async ({page, context}) => {
  const output = process.env.CODEPULSE_KINDE_STORAGE_STATE;
  if (!output) throw new Error('Set CODEPULSE_KINDE_STORAGE_STATE to a writable JSON path.');
  await page.goto('/login');
  const provider = process.env.CODEPULSE_KINDE_PROVIDER || 'Google';
  await page.getByRole('link', {name:provider, exact:true}).click();
  await expect(page).toHaveURL(/\/workspace(?:$|[?#])/,{timeout:180000});
  await expect(page.getByRole('heading',{name:'Projects',exact:true})).toBeVisible();
  await context.storageState({path: output});
});
