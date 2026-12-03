import { expect, test, type Page } from '@playwright/test';

// Isolated browser fixtures only; no credentials, sessions or database writes on the real Backend.
async function authFixture(page: Page, role = 'customer', alreadySignedIn = false, failFirst = false) {
  let signedIn = alreadySignedIn;
  let attempts = 0;
  const user = {id:'900',name:'Kiểm tra điều hướng',email:'navigation@example.invalid',role,role_label:role};
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/v1/auth/me') return route.fulfill({status:signedIn ? 200 : 401,json:signedIn ? {user,csrf_token:null} : {detail:'Chưa đăng nhập'}});
    if (path === '/api/v1/auth/login') {
      attempts++;
      if (failFirst && attempts === 1) return route.fulfill({status:401,json:{detail:'Thông tin đăng nhập không đúng'}});
      signedIn = true;
      return route.fulfill({json:{user,csrf_token:null}});
    }
    if (path === '/api/v1/auth/register') return route.fulfill({status:201,json:{}});
    if (path.endsWith('/ticket-types') || path.endsWith('/ticket-statuses')) return route.fulfill({json:[]});
    if (path === '/api/v1/customer/attachment-policy') return route.fulfill({json:{max_bytes:5242880,extensions:['.png']}});
    if (path === '/api/v1/customer/reviews') return route.fulfill({json:{items:[],total:0,page:1,page_size:5,pending:0}});
    if (path === '/api/v1/customer/overview') return route.fulfill({json:{total:0,active:0,resolved:0,closed:0}});
    if (path === '/api/v1/customer/tickets') return route.fulfill({json:{items:[],total:0,page:1,page_size:5}});
    // Other dashboards need not fetch real business data to verify auth routing.
    return route.fulfill({status:503,json:{detail:'Dữ liệu ngoài phạm vi fixture điều hướng'}});
  });
  return { attempts: () => attempts, reset: () => {signedIn = false;} };
}
async function login(page: Page) {
  await page.getByLabel('Email',{exact:true}).fill('navigation@example.invalid');
  await page.getByLabel('Mật khẩu',{exact:true}).fill('Fixture-password-only');
  await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();
}

for (const [section, name, destination] of [
  ['.hero','Gửi yêu cầu hỗ trợ','/customer/tickets/new'],
  ['.hero','Tra cứu phiếu','/customer/tickets'],
  ['.cta','Gửi yêu cầu hỗ trợ','/customer/tickets/new'],
] as const) test(`CTA ${section} ${name} preserves destination through refresh and failed login`,async({page})=>{
  const fixture=await authFixture(page,'customer',false,true);
  await page.goto('/');
  await page.locator(section).getByRole('link',{name,exact:true}).click();
  await expect(page).toHaveURL(`/login?returnTo=${encodeURIComponent(destination)}`);
  await page.reload();
  await login(page);
  await expect(page.getByRole('alert')).toHaveText('Thông tin đăng nhập không đúng');
  expect(new URL(page.url()).searchParams.get('returnTo')).toBe(destination);
  await login(page);
  await expect(page).toHaveURL(destination);
  await expect(page.getByRole('heading',{name:destination.endsWith('new')?'Tạo phiếu yêu cầu':'Lịch sử yêu cầu',exact:true})).toBeVisible();
  expect(fixture.attempts()).toBe(2);
});

test('signed-in customer CTAs go directly to their functions',async({page})=>{
  const fixture=await authFixture(page,'customer',true);
  for (const [name,path] of [['Gửi yêu cầu hỗ trợ','/customer/tickets/new'],['Tra cứu phiếu','/customer/tickets']]) {
    await page.goto('/');await page.locator('.hero').getByRole('link',{name,exact:true}).click();
    await expect(page).toHaveURL(path);
  }
  expect(fixture.attempts()).toBe(0);
});

for (const role of ['customer','staff','manager']) test(`ordinary login and role-safe return destination: ${role}`,async({page})=>{
  const fixture=await authFixture(page,role);
  await page.goto('/');await page.locator('.header-action').click();
  await expect(page).toHaveURL('/login');await login(page);await expect(page).toHaveURL(`/${role}`);
  fixture.reset();
  await page.goto('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');await login(page);
  await expect(page).toHaveURL(role==='customer'?'/customer/tickets/new':`/${role}`);
  if (role!=='customer') {
    await page.goto('/customer/tickets/new');await expect(page).toHaveURL(`/${role}`);
  }
  expect(fixture.attempts()).toBe(2);
});

test('unsafe, unknown and authentication destinations fall back safely',async({page})=>{
  const fixture=await authFixture(page);
  for (const returnTo of ['https://evil.invalid','//evil.invalid','/\\evil.invalid','javascript:alert(1)','/not-a-route','/customer/unknown','/login','/customer/%2f%2fevil.invalid']) {
    fixture.reset();await page.goto(`/login?${new URLSearchParams({returnTo})}`);await login(page);
    await expect(page).toHaveURL('/customer');
  }
});

test('registration links retain the validated destination and list filters survive login',async({page})=>{
  await authFixture(page);
  const destination='/customer/tickets?status=MOI&page=2';
  await page.goto(`/login?${new URLSearchParams({returnTo:destination})}`);
  await page.getByRole('link',{name:'Đăng ký',exact:true}).click();
  expect(new URL(page.url()).searchParams.get('returnTo')).toBe(destination);
  await page.getByLabel('Họ và tên',{exact:true}).fill('Khách hàng kiểm tra');
  await page.getByLabel('Email',{exact:true}).fill('navigation@example.invalid');
  await page.getByLabel('Mật khẩu',{exact:true}).fill('Fixture-password-only');
  await page.getByLabel('Xác nhận mật khẩu',{exact:true}).fill('Fixture-password-only');
  await page.getByRole('button',{name:'Đăng ký',exact:true}).click();
  await expect(page.getByRole('status')).toContainText('Đăng ký thành công');
  expect(new URL(page.url()).searchParams.get('returnTo')).toBe(destination);
  await login(page);await expect(page).toHaveURL(destination);
});

for (const theme of ['light','dark']) test(`landing copy and layout: ${theme}`,async({page},info)=>{
  await authFixture(page);
  await page.addInitScript(value=>localStorage.setItem('helpdesk-theme',value),theme);
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
  for (const title of ['Gửi và quản lý yêu cầu hỗ trợ','Theo dõi tiến độ xử lý','Trao đổi với nhân viên hỗ trợ','Điều phối và thống kê hỗ trợ']) await expect(page.locator('#features').getByRole('heading',{name:title,exact:true})).toBeVisible();
  await expect(page.locator('#features .preview-heading .badge')).toHaveText('Minh họa');
  await expect(page.locator('#process article')).toHaveCount(3);
  await expect(page.locator('#process')).toContainText('Nhân viên kiểm tra yêu cầu, lập Phiếu hỗ trợ khi phù hợp');
  await expect(page.locator('#process')).toContainText('xác nhận khi vấn đề được giải quyết');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.screenshot({path:`test-results/landing-${info.project.name}-${theme}.png`,fullPage:true,scale:'css'});
});

test('legacy protected entrypoints and footer CTAs keep their destinations',async({page})=>{
  await authFixture(page);
  for (const path of ['/customer','/customer/tickets','/customer/tickets/new','/customer/profile','/staff','/manager','/support/new','/support/lookup']) {
    await page.goto(path);await expect(page).toHaveURL(/\/login\?returnTo=/);
    expect(new URL(page.url()).searchParams.get('returnTo')).toBe(path==='/support/new'?'/customer/tickets/new':path==='/support/lookup'?'/customer/tickets':path);
  }
  for (const [name,destination] of [['Gửi yêu cầu hỗ trợ','/customer/tickets/new'],['Tra cứu phiếu','/customer/tickets']]) {
    await page.goto('/');await page.locator('footer').getByRole('link',{name,exact:true}).click();
    await expect(page).toHaveURL(`/login?returnTo=${encodeURIComponent(destination)}`);
  }
});
