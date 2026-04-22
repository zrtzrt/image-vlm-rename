import React from 'react'
import { Outlet, useNavigate, useLocation } from 'react-router-dom'
import { Layout, Menu, Button, Dropdown, Typography, Modal, Form, Input, message, Drawer } from 'antd'
import { UploadOutlined, HistoryOutlined, UserOutlined, LogoutOutlined, TeamOutlined, KeyOutlined, MenuOutlined } from '@ant-design/icons'
import { authApi } from '../api'

const { Header, Content } = Layout

export default function MainLayout() {
  const navigate = useNavigate()
  const location = useLocation()
  const user = JSON.parse(localStorage.getItem('user') || '{}')
  const [pwdModalOpen, setPwdModalOpen] = React.useState(false)
  const [pwdForm] = Form.useForm()
  const [pwdLoading, setPwdLoading] = React.useState(false)
  const [drawerOpen, setDrawerOpen] = React.useState(false)

  const isMobile = window.innerWidth < 768

  const menuItems = [
    { key: '/', icon: <UploadOutlined />, label: '识别重命名' },
    { key: '/history', icon: <HistoryOutlined />, label: '使用记录' },
  ]

  if (user.role === 'admin') {
    menuItems.push({ key: '/admin', icon: <TeamOutlined />, label: '管理后台' })
  }

  const selectedKey = menuItems.find((item) => item.key === location.pathname)?.key || '/'

  const handleLogout = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    navigate('/login')
  }

  const handleChangePassword = async (values) => {
    setPwdLoading(true)
    try {
      await authApi.changePassword(values)
      message.success('密码已修改，请重新登录')
      setPwdModalOpen(false)
      pwdForm.resetFields()
      handleLogout()
    } catch (err) {
      message.error(err.response?.data?.msg || '修改失败')
    } finally {
      setPwdLoading(false)
    }
  }

  const userMenu = {
    items: [
      { key: 'profile', icon: <UserOutlined />, label: user.username, disabled: true },
      { key: 'changePwd', icon: <KeyOutlined />, label: '修改密码', onClick: () => setPwdModalOpen(true) },
      { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: handleLogout },
    ],
  }

  const handleMenuClick = (key) => {
    navigate(key)
    setDrawerOpen(false)
  }

  return (
    <Layout>
      <Header style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: isMobile ? '0 12px' : '0 24px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: isMobile ? 8 : 24 }}>
          {isMobile && (
            <Button type="text" icon={<MenuOutlined />} onClick={() => setDrawerOpen(true)} style={{ color: '#fff', fontSize: 18 }} />
          )}
          <Typography.Title level={isMobile ? 5 : 4} style={{ color: '#fff', margin: 0, whiteSpace: 'nowrap' }}>
            {isMobile ? '图片识别' : '图片识别重命名'}
          </Typography.Title>
          {!isMobile && (
            <Menu
              theme="dark"
              mode="horizontal"
              selectedKeys={[selectedKey]}
              items={menuItems}
              onClick={({ key }) => navigate(key)}
              style={{ border: 'none' }}
            />
          )}
        </div>
        <Dropdown menu={userMenu}>
          <Button type="text" icon={<UserOutlined />} style={{ color: '#fff' }}>
            {isMobile ? '' : user.username}
          </Button>
        </Dropdown>
      </Header>

      {/* Mobile drawer menu */}
      <Drawer
        title="菜单"
        placement="left"
        onClose={() => setDrawerOpen(false)}
        open={drawerOpen}
        width={250}
        bodyStyle={{ padding: 0 }}
      >
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) => handleMenuClick(key)}
          style={{ border: 'none' }}
        />
      </Drawer>

      <Content style={{ padding: isMobile ? '12px' : '24px', maxWidth: 1400, margin: '0 auto', width: '100%' }}>
        <Outlet />
      </Content>

      <Modal
        title="修改密码"
        open={pwdModalOpen}
        onCancel={() => { setPwdModalOpen(false); pwdForm.resetFields() }}
        onOk={() => pwdForm.submit()}
        confirmLoading={pwdLoading}
      >
        <Form form={pwdForm} onFinish={handleChangePassword} layout="vertical">
          <Form.Item name="old_password" label="当前密码" rules={[{ required: true, message: '请输入当前密码' }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="new_password" label="新密码" rules={[
            { required: true, message: '请输入新密码' },
            { min: 6, message: '密码至少6个字符' },
          ]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </Layout>
  )
}
