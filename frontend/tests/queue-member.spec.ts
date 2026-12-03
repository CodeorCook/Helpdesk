import {test,expect} from '@playwright/test';

test('queue removes recommendation and sidebar copy, centers readable elapsed times',async({page})=>{
  const now=Date.parse('2026-12-02T00:00:00Z');
  await page.route('**/api/v1/**',async route=>{
    const url=new URL(route.request().url());const path=url.pathname;
    if(path.endsWith('/auth/me'))return route.fulfill({json:{user:{id:'7',name:'Fixture',role:'staff',role_label:'Nhân viên hỗ trợ',email:'fixture@example.com'}}});
    if(path.endsWith('/messages/internal-unread'))return route.fulfill({json:{available:true,total:2,items:[{ticket_id:'1',count:2}]}});
    if(path==='/api/v1/staff/tickets')return route.fulfill({json:{items:[
      {id:'1',title:'Quá hạn dài',type_name:'Bảo trì',created_at:new Date(now-8*86400000).toISOString(),response_due:new Date(now-(7*24+19)*3600000).toISOString(),sla_name:'SLA',recommended:true},
      {id:'2',title:'Quá hạn ngắn',created_at:new Date(now-86400000).toISOString(),response_due:new Date(now-4250000).toISOString(),sla_name:'SLA',recommended:true},
      {id:'3',title:'Chưa có hạn',created_at:new Date(now).toISOString(),response_due:null,sla_name:null,recommended:true},
    ],total:3,page:1,page_size:5,server_now:new Date(now).toISOString(),soon:0,overdue:2}});
    return route.fulfill({status:404,json:{detail:'Ngoài fixture'}});
  });
  await page.goto('/staff/queue');
  await expect(page.getByText('Ưu tiên cho bạn',{exact:true})).toHaveCount(0);
  await expect(page.locator('.sidebar')).not.toContainText('Mở yêu cầu đang chờ, kiểm tra nội dung');
  await expect(page.locator('.sidebar').getByLabel('2 tin nội bộ chưa đọc',{exact:true})).toBeVisible();
  await expect(page.locator('.staff-queue-table tbody tr').nth(0)).toContainText('Quá hạn 7 ngày 19 giờ 0 phút');
  await expect(page.locator('.staff-queue-table tbody tr').nth(1)).toContainText('Quá hạn 1 giờ 10 phút');
  await expect(page.locator('.staff-queue-table tbody tr').nth(2)).toContainText('Chưa có hạn');
  await expect(page.getByRole('columnheader',{name:'Trạng thái chờ'})).toHaveCSS('text-align','center');
  await expect(page.locator('.queue-clock').first()).toHaveCSS('align-items','center');
  await expect(page.getByRole('link',{name:'#HT-1 · Quá hạn dài'})).toHaveAttribute('href','/staff/requests/1');
});

test('nested member autocomplete prevents duplicates and other groups and sends selected ID',async({page})=>{
  const searches:string[]=[];const posts:Record<string,string>[]=[];
  const existing={id:'23',name:'Đã thuộc nhóm này',status:'HOAT_DONG',workload:0,memberships:[{id:'1',name:'Nhóm thử',pending:0}]};
  const group={id:'1',name:'Nhóm thử',description:null,active:true,members:1,pending:0,type_count:0,people:[existing],types:[],stats:{}};
  await page.route('**/api/v1/**',async route=>{
    const req=route.request();const url=new URL(req.url());const path=url.pathname;
    if(path.endsWith('/auth/me'))return route.fulfill({json:{user:{id:'7',name:'Quản lý thử',role:'manager',role_label:'Quản lý',email:'fixture@example.com'}}});
    if(path.endsWith('/auth/csrf'))return route.fulfill({json:{csrf_token:'fixture'}});
    if(path.endsWith('/messages/internal-unread'))return route.fulfill({json:{available:true,total:0,items:[]}});
    if(path==='/api/v1/manager/groups')return route.fulfill({json:{items:[group],total:1,page:1,page_size:20}});
    if(path==='/api/v1/manager/groups/1')return route.fulfill({json:group});
    if(path==='/api/v1/manager/users'){
      expect(url.searchParams.get('role')).toBe('NHAN_VIEN');expect(url.searchParams.get('status')).toBe('HOAT_DONG');expect(url.searchParams.get('page_size')).toBe('8');
      const search=url.searchParams.get('search')!;searches.push(search);
      if(search==='cu'){await new Promise(resolve=>setTimeout(resolve,700));return route.fulfill({json:{items:[{id:'99',name:'Kết quả cũ',email:'old@example.com',role:'NHAN_VIEN',status:'HOAT_DONG',memberships:[]}],total:1,page:1,page_size:8}}).catch(()=>{});}
      return route.fulfill({json:{items:[
        {...existing,email:'existing@example.com',role:'NHAN_VIEN'},
        {id:'22',name:'Thuộc nhóm khác',email:'other@example.com',role:'NHAN_VIEN',status:'HOAT_DONG',memberships:[{id:'2',name:'Nhóm khác',pending:0}]},
        {id:'21',name:'Nhân viên có thể thêm',email:'free@example.com',role:'NHAN_VIEN',status:'HOAT_DONG',memberships:[]},
      ],total:3,page:1,page_size:8}});
    }
    if(path==='/api/v1/manager/groups/1/members'){posts.push(req.postDataJSON());return route.fulfill({json:{message:'Đã thêm'}});}
    return route.fulfill({status:404,json:{detail:'Ngoài fixture'}});
  });
  await page.goto('/manager/groups');await page.getByRole('button',{name:'Chỉnh sửa nhóm Nhóm thử',exact:true}).click();
  const parent=page.getByRole('dialog',{name:'Chỉnh sửa nhóm · Nhóm thử',exact:true});
  await parent.getByRole('button',{name:'Thêm thành viên',exact:true}).click();
  const dialog=page.getByRole('dialog',{name:'Thêm thành viên',exact:true});
  const input=dialog.getByRole('combobox',{name:'Tìm và chọn nhân viên',exact:true});
  const add=dialog.getByRole('button',{name:'Thêm vào nhóm',exact:true});
  await expect(add).toBeDisabled();await expect(dialog.getByRole('button',{name:'Tìm nhân viên',exact:true})).toHaveCount(0);
  await input.fill('a');await page.waitForTimeout(350);expect(searches).toEqual([]);
  await input.fill('cu');await expect.poll(()=>searches.includes('cu')).toBe(true);await input.fill('nh');
  const free=dialog.getByRole('option',{name:/Nhân viên có thể thêm/});await expect(free).toBeVisible();
  await page.waitForTimeout(750);await expect(dialog.getByRole('option',{name:/Kết quả cũ/})).toHaveCount(0);
  const other=dialog.getByRole('option',{name:/Thuộc nhóm khác/});await expect(other).toHaveAttribute('aria-disabled','true');
  // Exercise the handler guard even if a click is delivered to an aria-disabled option.
  await other.click({force:true});await expect(add).toBeDisabled();
  await expect(dialog.getByRole('option',{name:/Đã thuộc nhóm này/})).toHaveAttribute('aria-disabled','true');
  await input.press('ArrowDown');await input.press('Enter');await expect(add).toBeEnabled();
  await expect(dialog.getByText('Đã chọn:',{exact:false})).toContainText('#21');
  await input.fill('nhân');await expect(add).toBeDisabled();await expect(free).toBeVisible();
  await input.press('Escape');await expect(dialog.getByRole('listbox')).toHaveCount(0);await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();await expect(parent).toBeVisible();
  await expect(parent.getByRole('button',{name:'Thêm thành viên',exact:true})).toBeFocused();
  await parent.getByRole('button',{name:'Thêm thành viên',exact:true}).click();await input.fill('nh');await free.click();
  for(const theme of ['light','dark']){
    await page.evaluate(theme=>{localStorage.setItem('helpdesk-theme',theme);window.dispatchEvent(new StorageEvent('storage',{key:'helpdesk-theme'}));},theme);
    await expect(input).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
  }
  await add.click();await expect(dialog).not.toBeVisible();expect(posts).toEqual([{employee_id:'21'}]);
});
