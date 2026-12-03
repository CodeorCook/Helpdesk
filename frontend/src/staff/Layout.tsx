import { UnreadMessagesProvider, InternalUnreadBadge } from '../chat/UnreadMessages';
import { ThemeSwitcher } from '../theme';
import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Brand, Button, PageContainer } from '../components';
import { useAuth } from '../auth';
import { AccountIdentity } from '../passwords';

export function StaffLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');

  const links = [
    ['', 'Tổng quan'],
    ['queue', 'Yêu cầu chờ tiếp nhận'],
    ['mine', 'Phiếu của tôi'],
    ['new', 'Lập phiếu thay khách'],
  ];

  return (
    <UnreadMessagesProvider role="staff"><div className="dashboard customer-dashboard staff-dashboard">
      <aside className="sidebar">
        <Brand dashboard />
        <AccountIdentity/>
        <div className="sidebar-menu">
          <nav className="customer-nav" aria-label="Không gian Nhân viên hỗ trợ">
            {links.map(([path, label]) => (
              <NavLink
                end
                key={path}
                to={`/staff${path ? `/${path}` : ''}`}
                className={({ isActive }) => isActive ? 'sidebar-active' : 'sidebar-link'}
              >
                {label}{path==='mine'&&<InternalUnreadBadge compact/>}
              </NavLink>
            ))}
          </nav>
        </div>
        <div className="sidebar-footer">
          <ThemeSwitcher />
          <Button className="secondary" onClick={() => void logout().then(() => navigate('/login')).catch(e => setError(e.message))}>
            Đăng xuất
          </Button>
          {error && <p role="alert">{error}</p>}
        </div>
      </aside>
      <main id="main-content" className="dashboard-main">
        <div className="dashboard-top"><span>Không gian hỗ trợ nội thất</span><span className="badge">Nhân viên hỗ trợ</span></div>
        <PageContainer><Outlet /></PageContainer>
      </main>
    </div></UnreadMessagesProvider>
  );
}
