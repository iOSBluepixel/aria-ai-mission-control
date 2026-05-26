import os
import json
import http.server
import socketserver
from pathlib import Path

PORT = 3100
WORKSPACE_DIR = "mini-services/ai-engine/workspaces/Modern_ERP_Employee_Management_System_1779361077"

# Extremely simple HTTP server to serve a compiled version of the React components
class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            
            # Read components and create a quick HTML preview
            components_html = """
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>ERP System Preview</title>
                <script src="https://cdn.tailwindcss.com"></script>
                <script src="https://unpkg.com/react@18/umd/react.development.js"></script>
                <script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
                <script src="https://unpkg.com/babel-standalone@6/babel.min.js"></script>
            </head>
            <body class="bg-slate-900 text-white min-h-screen">
                <div id="root"></div>
                <script type="text/babel">
                    const App = () => {
                        return (
                            <div className="flex h-screen bg-gray-100">
                                {/* Sidebar */}
                                <div className="w-64 bg-gray-800 text-white flex flex-col">
                                    <div className="p-4 border-b border-gray-700">
                                        <h1 className="text-xl font-bold">Modern ERP System</h1>
                                    </div>
                                    <nav className="flex-1 p-4 space-y-2">
                                        <a href="#" className="block p-2 bg-gray-700 rounded hover:bg-gray-600 transition-colors">Dashboard</a>
                                        <a href="#" className="block p-2 text-gray-300 hover:bg-gray-700 rounded transition-colors">Employees</a>
                                        <a href="#" className="block p-2 text-gray-300 hover:bg-gray-700 rounded transition-colors">Attendance</a>
                                        <a href="#" className="block p-2 text-gray-300 hover:bg-gray-700 rounded transition-colors">Leaves</a>
                                        <a href="#" className="block p-2 text-gray-300 hover:bg-gray-700 rounded transition-colors">Chat</a>
                                    </nav>
                                    <div className="p-4 border-t border-gray-700">
                                        <div className="flex items-center space-x-3">
                                            <div className="w-8 h-8 rounded-full bg-blue-500 flex items-center justify-center">A</div>
                                            <div>
                                                <p className="text-sm font-medium">Admin User</p>
                                                <p className="text-xs text-gray-400">admin@erp.com</p>
                                            </div>
                                        </div>
                                    </div>
                                </div>

                                {/* Main Content */}
                                <div className="flex-1 flex flex-col overflow-hidden text-gray-900">
                                    <header className="bg-white shadow-sm h-16 flex items-center px-6 justify-between border-b">
                                        <h2 className="text-xl font-semibold text-gray-800">Dashboard</h2>
                                        <div className="flex space-x-4">
                                            <button className="bg-blue-600 text-white px-4 py-2 rounded-md shadow hover:bg-blue-700 transition">Clock In</button>
                                        </div>
                                    </header>
                                    
                                    <main className="flex-1 overflow-x-hidden overflow-y-auto bg-gray-50 p-6">
                                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-6">
                                            {/* Stat Cards */}
                                            {[
                                                { title: 'Total Employees', value: '1,240', color: 'text-blue-600' },
                                                { title: 'Present Today', value: '1,180', color: 'text-emerald-600' },
                                                { title: 'On Leave', value: '45', color: 'text-amber-600' },
                                                { title: 'Pending Requests', value: '12', color: 'text-rose-600' }
                                            ].map((stat, i) => (
                                                <div key={i} className="bg-white p-6 rounded-lg shadow-sm border border-gray-100 flex flex-col">
                                                    <span className="text-gray-500 text-sm font-medium mb-1">{stat.title}</span>
                                                    <span className={`text-3xl font-bold ${stat.color}`}>{stat.value}</span>
                                                </div>
                                            ))}
                                        </div>
                                        
                                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                                            <div className="lg:col-span-2 bg-white rounded-lg shadow-sm border border-gray-100 p-6">
                                                <h3 className="text-lg font-semibold mb-4 border-b pb-2">Recent Activity</h3>
                                                <div className="space-y-4">
                                                    {[
                                                        { action: 'John Doe clocked in', time: '09:00 AM' },
                                                        { action: 'Sarah Smith requested Sick Leave', time: '09:15 AM' },
                                                        { action: 'Mike Johnson approved leave for Team A', time: '10:30 AM' }
                                                    ].map((act, i) => (
                                                        <div key={i} className="flex justify-between items-center py-2 border-b border-gray-50 last:border-0">
                                                            <span className="text-gray-700">{act.action}</span>
                                                            <span className="text-sm text-gray-400">{act.time}</span>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                            
                                            <div className="bg-white rounded-lg shadow-sm border border-gray-100 p-6">
                                                <h3 className="text-lg font-semibold mb-4 border-b pb-2">Quick Actions</h3>
                                                <div className="space-y-3">
                                                    <button className="w-full text-left px-4 py-3 border border-gray-200 rounded-md hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700 transition">Add New Employee</button>
                                                    <button className="w-full text-left px-4 py-3 border border-gray-200 rounded-md hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700 transition">Review Leave Requests</button>
                                                    <button className="w-full text-left px-4 py-3 border border-gray-200 rounded-md hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700 transition">Generate Report</button>
                                                </div>
                                            </div>
                                        </div>
                                    </main>
                                </div>
                            </div>
                        );
                    };

                    const root = ReactDOM.createRoot(document.getElementById('root'));
                    root.render(<App />);
                </script>
            </body>
            </html>
            """
            self.wfile.write(components_html.encode('utf-8'))
        else:
            super().do_GET()

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving frontend mock at port {PORT}")
    httpd.serve_forever()
