import { expect, test, type Page } from '@playwright/test';
import { randomBytes } from 'node:crypto';

const neutral='Nếu email tồn tại và đủ điều kiện, hướng dẫn đặt lại mật khẩu sẽ được gửi đến hộp thư của bạn.';
// Deliberately non-secret URL fixture; never corresponds to a database recovery token.
const URL_TOKEN_FIXTURE='fixture_'.repeat(5)+'123';
async function chooseTheme(page:Page, theme:'light'|'dark'|'system') {
  // Simulate the existing cross-tab preference sync while a native modal is open.
  await page.evaluate(theme=>{
    localStorage.setItem('helpdesk-theme',theme);
    window.dispatchEvent(new StorageEvent('storage',{key:'helpdesk-theme'}));
  },theme);
}

test('password theme follows live preference and system changes',async({page})=>{
  await fixture(page);
  await page.goto('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');
  await page.getByRole('button',{name:'Quên mật khẩu',exact:true}).click();
  const dialog=page.getByRole('dialog',{name:'Quên mật khẩu',exact:true});
  for(const theme of ['light','dark'] as const) {
    await chooseTheme(page,theme);
    await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
    await expect(dialog).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
    await expect(dialog.getByLabel('Email',{exact:true})).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
    expect(await dialog.evaluate(el=>{
      const reference=document.createElement('span');reference.style.backgroundColor='var(--overlay)';
      document.body.append(reference);
      const matches=getComputedStyle(el,'::backdrop').backgroundColor===getComputedStyle(reference).backgroundColor;
      reference.remove();return matches;
    })).toBe(true);
  }
  await dialog.getByLabel('Email',{exact:true}).fill('fixture@example.com');
  await dialog.getByRole('button',{name:'Gửi liên kết khôi phục'}).click();
  await expect(dialog.getByRole('status')).toHaveCSS('color','rgb(143, 225, 214)');
  await chooseTheme(page,'light');
  await expect(dialog.getByRole('status')).toHaveCSS('color','rgb(8, 107, 113)');
  await chooseTheme(page,'system');
  await page.emulateMedia({colorScheme:'dark'});
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await expect(dialog).toHaveCSS('background-color','rgb(21, 40, 45)');
  await page.emulateMedia({colorScheme:'light'});
  await expect(dialog).toHaveCSS('background-color','rgb(255, 255, 255)');
  await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();
  await expect(page).toHaveURL('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');
});

test('reset and shared change password surfaces inherit both themes',async({page})=>{
  await fixture(page,'customer',true);
  await page.goto(`/reset-password#token=${URL_TOKEN_FIXTURE}`);
  for(const theme of ['light','dark'] as const) {
    await chooseTheme(page,theme);
    await expect(page.locator('.auth-password-page .panel')).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
    await expect(page.getByLabel('Mật khẩu mới',{exact:true})).toBeVisible();
  }
  await page.goto('/customer');await page.locator('.identity').click();
  await page.getByRole('dialog',{name:'Thông tin cá nhân',exact:true}).getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();
  const dialog=page.getByRole('dialog',{name:'Đổi mật khẩu',exact:true});
  for(const theme of ['light','dark'] as const) {
    await chooseTheme(page,theme);
    await expect(dialog).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
    await expect(dialog.getByLabel('Mật khẩu hiện tại',{exact:true})).toBeVisible();
  }
  await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();
});
async function fixture(page:Page,role='customer',signedIn=false) {
  const calls:{path:string;body:Record<string,string>;csrf:string|undefined}[]=[];
  let rejectReset=true;let rejectChange=true;let rejectForgot=false;
  await page.route('**/api/v1/**',async route=>{
    const req=route.request();const path=new URL(req.url()).pathname.replace('/api/v1','');
    if(path==='/auth/me')return route.fulfill({status:signedIn?200:401,json:signedIn?{user:{id:'7',name:'Tài khoản kiểm tra',email:'fixture@example.com',role,role_label:role},csrf_token:null}:{detail:'Chưa đăng nhập'}});
    if(path==='/auth/csrf')return route.fulfill({json:{csrf_token:'isolated-csrf'}});
    if(['/auth/forgot-password','/auth/reset-password','/auth/change-password'].includes(path)) {
      calls.push({path,body:req.postDataJSON(),csrf:req.headers()['x-csrf-token']});
      await new Promise(resolve=>setTimeout(resolve,400));
      if(path==='/auth/forgot-password')return route.fulfill(rejectForgot?{status:503,json:{detail:'Chưa thể gửi yêu cầu. Vui lòng thử lại.'}}:{json:{message:neutral}});
      if(path==='/auth/reset-password'&&rejectReset)return route.fulfill({status:400,json:{detail:'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu liên kết mới.'}});
      if(path==='/auth/change-password'&&rejectChange)return route.fulfill({status:400,json:{detail:'Mật khẩu hiện tại không chính xác.'}});
      signedIn=false;
      return route.fulfill({json:{message:path==='/auth/reset-password'?'Đặt lại mật khẩu thành công. Vui lòng đăng nhập bằng mật khẩu mới.':'Đổi mật khẩu thành công. Vui lòng đăng nhập lại để tiếp tục sử dụng.'}});
    }
    if(path==='/customer/profile')return route.fulfill({json:{name:'Tài khoản kiểm tra',email:'fixture@example.com',phone:null,gender:null}});
    if(path==='/customer/overview')return route.fulfill({json:{total:0,active:0,resolved:0,closed:0}});
    if(path==='/customer/tickets')return route.fulfill({json:{items:[],total:0,page:1,page_size:5}});
    if(path==='/customer/reviews')return route.fulfill({json:{items:[],total:0,page:1,page_size:5,pending:0}});
    return route.fulfill({status:503,json:{detail:'Dữ liệu ngoài phạm vi fixture mật khẩu'}});
  });
  return {calls,acceptReset:()=>{rejectReset=false;},acceptChange:()=>{rejectChange=false;},failForgot:(value:boolean)=>{rejectForgot=value;}};
}

test('late auth snapshot cannot restore a session after password reset',async({page})=>{
  const pending: (()=>void)[]=[];
  await page.route('**/api/v1/**',async route=>{
    const path=new URL(route.request().url()).pathname;
    if(path.endsWith('/auth/me')) {
      await new Promise<void>(resolve=>pending.push(resolve));
      return route.fulfill({json:{user:{id:'7',name:'Fixture',email:'fixture@example.com',role:'customer',role_label:'Khách hàng'}}});
    }
    if(path.endsWith('/auth/reset-password'))return route.fulfill({json:{message:'Đặt lại mật khẩu thành công. Vui lòng đăng nhập bằng mật khẩu mới.'}});
    return route.fulfill({status:503,json:{detail:'Unexpected fixture request'}});
  });
  await page.goto(`/reset-password#token=${URL_TOKEN_FIXTURE}`,{waitUntil:'domcontentloaded'});
  const password='New passphrase 7 '+randomBytes(16).toString('hex');
  await page.getByLabel('Mật khẩu mới',{exact:true}).fill(password);await page.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill(password);
  await page.getByRole('button',{name:'Đặt lại mật khẩu',exact:true}).click();await expect(page.getByRole('status')).toContainText('thành công');
  expect(pending.length).toBeGreaterThan(0);pending.forEach(resolve=>resolve());
  await page.getByRole('link',{name:'Quay lại đăng nhập'}).click();await expect(page).toHaveURL('/login');
  await expect(page.getByRole('heading',{name:'Chào mừng trở lại!'})).toBeVisible();
});

for(const theme of ['light','dark']) {
  test(`forgot password popup preserves returnTo and handles errors · ${theme}`,async({page},info)=>{
    const f=await fixture(page);await page.addInitScript(theme=>localStorage.setItem('helpdesk-theme',theme),theme);
    await page.goto('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');
    await expect(page.getByLabel('Ghi nhớ đăng nhập')).toHaveCount(0);
    await page.getByLabel('Email',{exact:true}).fill('fixture@example.com');
    const trigger=page.getByRole('button',{name:'Quên mật khẩu',exact:true});
    const dialog=page.getByRole('dialog',{name:'Quên mật khẩu',exact:true});
    await trigger.click();await expect(page).toHaveURL('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');
    await expect(dialog.getByLabel('Email',{exact:true})).toHaveValue('fixture@example.com');
    await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();await expect(trigger).toBeFocused();
    await trigger.click();await dialog.getByRole('button',{name:'Đóng',exact:true}).click();await expect(dialog).not.toBeVisible();
    await trigger.click();await dialog.getByRole('button',{name:'Hủy',exact:true}).click();await expect(dialog).not.toBeVisible();
    await trigger.click();await dialog.getByLabel('Email',{exact:true}).fill('bad');
    await dialog.getByRole('button',{name:'Gửi liên kết khôi phục'}).click();expect(f.calls).toHaveLength(0);
    await dialog.getByLabel('Email',{exact:true}).fill('fixture@example.com');
    f.failForgot(true);await dialog.getByRole('button',{name:'Gửi liên kết khôi phục'}).click();
    await expect(dialog.getByRole('alert')).toHaveText('Chưa thể gửi yêu cầu. Vui lòng thử lại.');await expect(dialog.getByRole('status')).toHaveCount(0);
    f.failForgot(false);await dialog.getByRole('button',{name:'Gửi liên kết khôi phục'}).click();
    await expect(dialog.getByRole('button',{name:'Đang gửi…'})).toBeDisabled();await page.keyboard.press('Escape');await expect(dialog).toBeVisible();
    await expect(dialog.getByRole('status')).toContainText(neutral);
    expect(f.calls).toHaveLength(2);expect(f.calls.every(c=>c.csrf===undefined&&c.path==='/auth/forgot-password')).toBeTruthy();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
    await page.screenshot({path:`test-results/forgot-${info.project.name}-${theme}.png`,fullPage:true,scale:'css'});
    await dialog.getByRole('button',{name:'Hủy',exact:true}).click();
    await expect(page).toHaveURL('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');
    await expect(page.getByLabel('Email',{exact:true})).toHaveValue('fixture@example.com');
    await page.goto('/forgot-password?returnTo=%2Fcustomer%2Ftickets%2Fnew');
    await expect(page).toHaveURL('/login?returnTo=%2Fcustomer%2Ftickets%2Fnew');await expect(dialog).toBeVisible();
    await dialog.getByRole('button',{name:'Hủy',exact:true}).click();
    await page.goto(`/reset-password#token=${URL_TOKEN_FIXTURE}`);await expect(page.getByRole('heading',{name:'Đặt lại mật khẩu',exact:true})).toBeVisible();
    await expect(page).toHaveURL('/reset-password');await expect(page.getByLabel('Mật khẩu mới',{exact:true})).toBeVisible();
  });

  test(`reset password removes fragment validates and never auto signs in · ${theme}`,async({page},info)=>{
    const f=await fixture(page);await page.addInitScript(theme=>localStorage.setItem('helpdesk-theme',theme),theme);
    const token=URL_TOKEN_FIXTURE;const password='A new passphrase 7 '+randomBytes(16).toString('hex');
    const leaked:string[]=[];page.on('request',r=>{if(r.url().includes(token))leaked.push('token in request URL');});
    await page.goto(`/reset-password#token=${token}`);await expect(page).toHaveURL('/reset-password');
    await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content','no-referrer');
    await page.getByLabel('Mật khẩu mới',{exact:true}).fill('abcdefghijklmnop');
    await page.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill('abcdefghijklmnop');
    await page.getByRole('button',{name:'Đặt lại mật khẩu',exact:true}).click();
    await expect(page.getByRole('alert')).toContainText('có chữ và số');expect(f.calls).toHaveLength(0);
    await page.getByLabel('Mật khẩu mới',{exact:true}).fill(password);
    await page.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill(password);
    await page.getByRole('button',{name:'Hiện mật khẩu mới',exact:true}).click();
    await expect(page.getByLabel('Mật khẩu mới',{exact:true})).toHaveAttribute('type','text');
    await page.getByRole('button',{name:'Ẩn mật khẩu mới',exact:true}).click();
    await page.getByRole('button',{name:'Đặt lại mật khẩu',exact:true}).click();
    await expect(page.getByRole('alert')).toContainText('không hợp lệ hoặc đã hết hạn');
    f.acceptReset();await page.getByRole('button',{name:'Đặt lại mật khẩu',exact:true}).click();
    await expect(page.getByRole('status')).toContainText('Đặt lại mật khẩu thành công');
    expect(f.calls.length).toBe(2);expect(f.calls.every(c=>c.csrf===undefined&&c.body.token===token)).toBeTruthy();expect(leaked).toEqual([]);
    await page.screenshot({path:`test-results/reset-${info.project.name}-${theme}.png`,fullPage:true,scale:'css'});
    await page.getByRole('link',{name:'Quay lại đăng nhập'}).click();await expect(page).toHaveURL('/login');
    await expect(page.getByLabel('Mật khẩu',{exact:true})).toHaveValue('');
    await page.goto('/reset-password');await expect(page.getByRole('alert')).toContainText('Liên kết không hợp lệ');
  });

  for(const role of ['customer','staff','manager']) test(`shared change password popup ${role} · ${theme}`,async({page},info)=>{
    const f=await fixture(page,role,true);await page.addInitScript(theme=>localStorage.setItem('helpdesk-theme',theme),theme);
    const oldPassword='Existing passphrase 7 '+randomBytes(16).toString('hex');const newPassword='New passphrase 8 '+randomBytes(16).toString('hex');
    await page.goto(`/${role}`);await page.locator('.identity').click();
    const parent=page.getByRole('dialog',{name:role==='customer'?'Thông tin cá nhân':'Thông tin tài khoản',exact:true});
    await expect(parent).toBeVisible();await parent.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();
    let dialog=page.getByRole('dialog',{name:'Đổi mật khẩu',exact:true});await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();await expect(parent).toBeVisible();
    await expect(parent.getByRole('button',{name:'Đổi mật khẩu',exact:true})).toBeFocused();
    await parent.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();dialog=page.getByRole('dialog',{name:'Đổi mật khẩu',exact:true});
    await dialog.screenshot({path:`test-results/change-dialog-${role}-${info.project.name}-${theme}.png`,scale:'css'});
    await dialog.getByLabel('Mật khẩu hiện tại',{exact:true}).fill(oldPassword);
    await dialog.getByLabel('Mật khẩu mới',{exact:true}).fill(oldPassword);
    await dialog.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill(oldPassword);
    await dialog.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();await expect(dialog.getByRole('alert')).toContainText('phải khác');expect(f.calls).toHaveLength(0);
    await dialog.getByLabel('Mật khẩu mới',{exact:true}).fill(newPassword);
    await dialog.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill('mismatch');
    await dialog.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();await expect(dialog.getByRole('alert')).toContainText('không khớp');
    await dialog.getByLabel('Xác nhận mật khẩu mới',{exact:true}).fill(newPassword);
    await dialog.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();await expect(dialog.getByRole('alert')).toContainText('hiện tại không chính xác');
    f.acceptChange();await dialog.getByRole('button',{name:'Đổi mật khẩu',exact:true}).click();
    await expect(dialog.getByRole('button',{name:'Đang đổi…'})).toBeDisabled();await page.keyboard.press('Escape');await expect(dialog).toBeVisible();
    await expect(page).toHaveURL('/login');await expect(page.getByRole('status')).toContainText('Đổi mật khẩu thành công');
    await expect(page.getByLabel('Mật khẩu',{exact:true})).toHaveValue('');
    expect(f.calls).toHaveLength(2);expect(f.calls.every(c=>c.csrf==='isolated-csrf'&&c.path==='/auth/change-password')).toBeTruthy();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
    await page.screenshot({path:`test-results/changed-${role}-${info.project.name}-${theme}.png`,fullPage:true,scale:'css'});
  });
}
