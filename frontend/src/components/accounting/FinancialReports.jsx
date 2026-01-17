import React, { useState, useEffect } from 'react';
import {
    fetchBalanceSheet,
    fetchAccountingProfitLoss,
    fetchPartnerLedger,
    fetchTaxReport,
    fetchTrialBalance,
    fetchGeneralLedger,
    fetchContacts,
    fetchAccounts
} from '../../api';

const FinancialReports = ({ token, defaultTab = 'balance-sheet', initialAccountId = null }) => {
    const [activeReport, setActiveReport] = useState(defaultTab);
    const [loading, setLoading] = useState(false);
    const [reportData, setReportData] = useState(null);
    const [error, setError] = useState(null);

    // Date filters
    const today = new Date().toISOString().split('T')[0];
    const yearStart = new Date().getFullYear() + '-01-01';
    const [asOfDate, setAsOfDate] = useState(today);
    const [fromDate, setFromDate] = useState(yearStart);
    const [toDate, setToDate] = useState(today);

    // Partner ledger
    const [partners, setPartners] = useState([]);
    const [selectedPartner, setSelectedPartner] = useState('');

    // General Ledger
    const [accounts, setAccounts] = useState([]);
    const [selectedAccount, setSelectedAccount] = useState('');

    // Auto-select account from props
    useEffect(() => {
        if (initialAccountId && activeReport === 'general-ledger') {
            setSelectedAccount(initialAccountId);
            // We need to wait for accounts to load? Not necessarily, but for UX it's nice.
            // But we can trigger generation immediately if we trust the ID.
            // Let's trigger it.
        }
    }, [initialAccountId, activeReport, token]); // Added dependencies

    // Auto-generate if account is selected via deep link
    useEffect(() => {
        if (initialAccountId && selectedAccount === initialAccountId && !reportData && !loading) {
            generateReport();
        }
    }, [selectedAccount, initialAccountId]); // Trigger when selectedAccount is updated to match initial

    const loadPartners = async () => {
        try {
            const data = await fetchContacts(token);
            setPartners(data);
        } catch (err) {
            console.error('Failed to load partners:', err);
        }
    };

    const loadAccounts = async () => {
        try {
            const data = await fetchAccounts(token);
            setAccounts(data);
        } catch (err) {
            console.error('Failed to load accounts:', err);
        }
    };

    useEffect(() => {
        if (activeReport === 'partner-ledger') loadPartners();
        if (activeReport === 'general-ledger') loadAccounts();
    }, [activeReport, token]);

    const generateReport = async () => {
        setLoading(true);
        setError(null);
        setReportData(null);

        try {
            let data;
            switch (activeReport) {
                case 'balance-sheet':
                    data = await fetchBalanceSheet(token, asOfDate);
                    break;
                case 'profit-loss':
                    data = await fetchAccountingProfitLoss(token, fromDate, toDate);
                    break;
                case 'partner-ledger':
                    if (!selectedPartner) {
                        setError('Please select a partner');
                        setLoading(false);
                        return;
                    }
                    data = await fetchPartnerLedger(token, selectedPartner, fromDate, toDate);
                    break;
                case 'tax-report':
                    data = await fetchTaxReport(token, fromDate, toDate);
                    break;
                case 'trial-balance':
                    data = await fetchTrialBalance(token, fromDate, toDate);
                    break;
                case 'general-ledger':
                    if (!selectedAccount) {
                        setError('Please select an account');
                        setLoading(false);
                        return;
                    }
                    data = await fetchGeneralLedger(token, selectedAccount, fromDate, toDate);
                    break;
                default:
                    throw new Error('Unknown report type');
            }
            setReportData(data);
        } catch (err) {
            console.error('Failed to generate report:', err);
            setError(err.message || 'Failed to generate report');
        } finally {
            setLoading(false);
        }
    };

    const formatCurrency = (amount) => {
        const val = amount || 0;
        const formatted = new Intl.NumberFormat('en-EG', {
            style: 'currency',
            currency: 'EGP',
            minimumFractionDigits: 2
        }).format(Math.abs(val));

        return val < 0 ? `(${formatted})` : formatted;
    };

    const getBalanceClass = (amount, defaultClass = 'text-gray-900 dark:text-white') => {
        return (amount || 0) < 0 ? 'text-red-600' : defaultClass;
    };

    const formatDate = (dateStr) => {
        return new Date(dateStr).toLocaleDateString('en-GB');
    };

    const reports = [
        { id: 'balance-sheet', name: 'Balance Sheet', nameAr: 'الميزانية العمومية', icon: '📊' },
        { id: 'profit-loss', name: 'Profit & Loss', nameAr: 'قائمة الدخل', icon: '📈' },
        { id: 'trial-balance', name: 'Trial Balance', nameAr: 'ميزان المراجعة', icon: '⚖️' },
        { id: 'general-ledger', name: 'General Ledger', nameAr: 'الأستاذ العام', icon: '📒' },
        { id: 'partner-ledger', name: 'Partner Ledger', nameAr: 'كشف حساب', icon: '👤' },
        { id: 'tax-report', name: 'Tax Report (Form 10)', nameAr: 'نموذج 10', icon: '🏛️' }
    ];

    const getButtonClass = (reportId) => {
        if (activeReport === reportId) {
            return 'bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400 border-l-4 border-blue-600';
        }
        return 'hover:bg-gray-50 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-300';
    };

    const getNetTaxClass = () => {
        return reportData?.net_tax_payable >= 0 ? 'text-red-600' : 'text-green-600';
    };

    return (
        <div className="p-6">
            <div className="mb-6">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
                    Financial Reports
                </h1>
                <p className="text-gray-500 dark:text-gray-400">
                    Egyptian Accounting Standards compliant reporting
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
                {/* Report Selection Sidebar */}
                <div className="lg:col-span-1">
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-4">
                        <h2 className="font-semibold text-gray-900 dark:text-white mb-4">Reports</h2>
                        <div className="space-y-2">
                            {reports.map(report => (
                                <button
                                    key={report.id}
                                    onClick={() => {
                                        setActiveReport(report.id);
                                        setReportData(null);
                                    }}
                                    className={`w-full px-4 py-3 rounded-lg text-left transition ${getButtonClass(report.id)}`}
                                >
                                    <div className="flex items-center gap-2">
                                        <span>{report.icon}</span>
                                        <div>
                                            <div className="font-medium">{report.name}</div>
                                            <div className="text-sm text-gray-500" dir="rtl">{report.nameAr}</div>
                                        </div>
                                    </div>
                                </button>
                            ))}
                        </div>
                    </div>
                </div>

                {/* Report Content */}
                <div className="lg:col-span-3">
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow">
                        {/* Parameters */}
                        <div className="p-4 border-b dark:border-gray-700">
                            <div className="flex flex-wrap gap-4 items-end">
                                {activeReport === 'balance-sheet' && (
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                                            As of Date
                                        </label>
                                        <input
                                            type="date"
                                            value={asOfDate}
                                            onChange={(e) => setAsOfDate(e.target.value)}
                                            className="px-3 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                        />
                                    </div>
                                )}

                                {['profit-loss', 'partner-ledger', 'tax-report', 'trial-balance', 'general-ledger'].includes(activeReport) && (
                                    <>
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                                                From Date
                                            </label>
                                            <input
                                                type="date"
                                                value={fromDate}
                                                onChange={(e) => setFromDate(e.target.value)}
                                                className="px-3 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                            />
                                        </div>
                                        <div>
                                            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                                                To Date
                                            </label>
                                            <input
                                                type="date"
                                                value={toDate}
                                                onChange={(e) => setToDate(e.target.value)}
                                                className="px-3 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                                            />
                                        </div>
                                    </>
                                )}

                                {activeReport === 'partner-ledger' && (
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                                            Partner
                                        </label>
                                        <select
                                            value={selectedPartner}
                                            onChange={(e) => setSelectedPartner(e.target.value)}
                                            className="px-3 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600 dark:text-white min-w-[200px]"
                                        >
                                            <option value="">Select partner...</option>
                                            {partners.map(p => (
                                                <option key={p.id} value={p.id}>{p.name}</option>
                                            ))}
                                        </select>
                                    </div>
                                )}

                                {activeReport === 'general-ledger' && (
                                    <div>
                                        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                                            Account
                                        </label>
                                        <select
                                            value={selectedAccount}
                                            onChange={(e) => setSelectedAccount(e.target.value)}
                                            className="px-3 py-2 border rounded-lg dark:bg-gray-700 dark:border-gray-600 dark:text-white min-w-[250px] flex-1"
                                        >
                                            <option value="">Select account...</option>
                                            {accounts.map(a => (
                                                <option key={a.id} value={a.id}>{a.code} - {a.name}</option>
                                            ))}
                                        </select>
                                    </div>
                                )}

                                <button
                                    onClick={generateReport}
                                    disabled={loading}
                                    className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-400"
                                >
                                    {loading ? 'Generating...' : 'Generate Report'}
                                </button>
                            </div>
                        </div>

                        {/* Report Display */}
                        <div className="p-6">
                            {error && (
                                <div className="p-4 bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 rounded-lg mb-4">
                                    {error}
                                </div>
                            )}

                            {!reportData && !loading && !error && (
                                <div className="text-center py-12 text-gray-500">
                                    <p>Configure the parameters above and click Generate Report</p>
                                </div>
                            )}

                            {loading && (
                                <div className="flex items-center justify-center py-12">
                                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
                                </div>
                            )}

                            {/* Balance Sheet */}
                            {reportData && activeReport === 'balance-sheet' && (
                                <div className="bg-white p-6 rounded-lg text-gray-900 shadow-sm border border-gray-200">
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900">
                                        Balance Sheet (الميزانية)
                                        <div className="text-sm font-normal text-gray-500">
                                            As of {formatDate(reportData.as_of_date)}
                                        </div>
                                    </h2>

                                    <div className="grid grid-cols-2 gap-8">
                                        <div>
                                            <h3 className="font-bold text-lg mb-4 text-gray-900 border-b pb-2">
                                                Assets (الأصول)
                                            </h3>
                                            {reportData.assets.map((item, idx) => (
                                                <div key={idx} className="flex justify-between py-1">
                                                    <span className="text-gray-700">
                                                        {item.account_code} {item.account_name}
                                                        {item.account_name_ar && <span className="text-gray-500 mr-1" dir="rtl"> - {item.account_name_ar}</span>}
                                                    </span>
                                                    <span className={`font-medium ${getBalanceClass(item.balance)}`}>{formatCurrency(item.balance)}</span>
                                                </div>
                                            ))}

                                            <div className="flex justify-between py-2 border-t mt-2 font-bold">
                                                <span>Total Assets (إجمالي الأصول)</span>
                                                <span className={`font-bold ${getBalanceClass(reportData.total_assets, 'text-blue-600')}`}>{formatCurrency(reportData.total_assets)}</span>
                                            </div>
                                        </div>

                                        <div>
                                            <h3 className="font-bold text-lg mb-4 text-gray-900 border-b pb-2">
                                                Liabilities & Equity (الخصوم وحقوق الملكية)
                                            </h3>

                                            <h4 className="font-medium text-gray-600 mt-4 mb-2">Liabilities (الخصوم)</h4>
                                            {reportData.liabilities.map((item, idx) => (
                                                <div key={idx} className="flex justify-between py-1">
                                                    <span className="text-gray-700">
                                                        {item.account_code} {item.account_name}
                                                        {item.account_name_ar && <span className="text-gray-500 mr-1" dir="rtl"> - {item.account_name_ar}</span>}
                                                    </span>
                                                    <span className={`font-medium ${getBalanceClass(item.balance)}`}>{formatCurrency(item.balance)}</span>
                                                </div>
                                            ))}

                                            <h4 className="font-medium text-gray-600 mt-4 mb-2">Equity (حقوق الملكية)</h4>
                                            {reportData.equity.map((item, idx) => (
                                                <div key={idx} className="flex justify-between py-1">
                                                    <span className="text-gray-700">
                                                        {item.account_code} {item.account_name}
                                                        {item.account_name_ar && <span className="text-gray-500 mr-1" dir="rtl"> - {item.account_name_ar}</span>}
                                                    </span>
                                                    <span className={`font-medium ${getBalanceClass(item.balance)}`}>{formatCurrency(item.balance)}</span>
                                                </div>
                                            ))}

                                            <div className="flex justify-between py-2 border-t mt-2 font-bold">
                                                <span>Total Liabilities & Equity (إجمالي الخصوم وحقوق الملكية)</span>
                                                <span className={`font-bold ${getBalanceClass(reportData.total_liabilities + reportData.total_equity, 'text-blue-600')}`}>
                                                    {formatCurrency(reportData.total_liabilities + reportData.total_equity)}
                                                </span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Profit & Loss */}
                            {reportData && activeReport === 'profit-loss' && (
                                <div className="bg-white p-6 rounded-lg text-gray-900 shadow-sm border border-gray-200">
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900">
                                        Profit & Loss Statement (قائمة الدخل)
                                        <div className="text-sm font-normal text-gray-500">
                                            {formatDate(reportData.from_date)} to {formatDate(reportData.to_date)}
                                        </div>
                                    </h2>

                                    <div className="max-w-2xl mx-auto">
                                        <h3 className="font-bold text-gray-900 mb-3">
                                            Revenues (الإيرادات)
                                        </h3>
                                        {reportData.revenues.map((item, idx) => (
                                            <div key={idx} className="flex justify-between py-1 pl-4">
                                                <span className="text-gray-700">{item.account_code} {item.account_name}</span>
                                                <span>{formatCurrency(item.amount)}</span>
                                            </div>
                                        ))}
                                        <div className="flex justify-between py-2 border-t font-medium">
                                            <span>Total Revenue</span>
                                            <span className="text-green-600">{formatCurrency(reportData.total_revenue)}</span>
                                        </div>

                                        <h3 className="font-bold text-gray-900 mb-3 mt-6">
                                            Expenses (المصروفات)
                                        </h3>
                                        {reportData.expenses.map((item, idx) => (
                                            <div key={idx} className="flex justify-between py-1 pl-4">
                                                <span className="text-gray-700">{item.account_code} {item.account_name}</span>
                                                <span>{formatCurrency(Math.abs(item.amount))}</span>
                                            </div>
                                        ))}
                                        <div className="flex justify-between py-2 border-t font-medium">
                                            <span>Total Expenses</span>
                                            <span className="text-red-600">{formatCurrency(Math.abs(reportData.total_expenses))}</span>
                                        </div>

                                        <div className="flex justify-between py-4 border-t-2 mt-4 text-lg font-bold">
                                            <span>Net Profit (صافي الربح)</span>
                                            <span className={`font-bold ${getBalanceClass(reportData.net_profit, 'text-green-600')}`}>
                                                {formatCurrency(reportData.net_profit)}
                                            </span>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Partner Ledger */}
                            {reportData && activeReport === 'partner-ledger' && (
                                <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200 text-gray-900">
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900">
                                        Statement of Account (كشف حساب)
                                        <div className="text-sm font-normal text-gray-500">
                                            {reportData.partner_name} | {formatDate(reportData.from_date)} to {formatDate(reportData.to_date)}
                                        </div>
                                    </h2>

                                    <table className="w-full">
                                        <thead className="bg-gray-50 border-b">
                                            <tr>
                                                <th className="px-4 py-2 text-left">Date</th>
                                                <th className="px-4 py-2 text-left">Reference</th>
                                                <th className="px-4 py-2 text-left">Description</th>
                                                <th className="px-4 py-2 text-right">Debit</th>
                                                <th className="px-4 py-2 text-right">Credit</th>
                                                <th className="px-4 py-2 text-right">Balance</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr className="bg-gray-100">
                                                <td colSpan="5" className="px-4 py-2 font-medium">Opening Balance</td>
                                                <td className={`px-4 py-2 text-right font-medium ${getBalanceClass(reportData.opening_balance)}`}>
                                                    {formatCurrency(reportData.opening_balance)}
                                                </td>
                                            </tr>
                                            {reportData.lines.map((line, idx) => (
                                                <tr key={idx} className="border-b hover:bg-gray-50 transition-colors">
                                                    <td className="px-4 py-2">{formatDate(line.date)}</td>
                                                    <td className="px-4 py-2">{line.ref || '-'}</td>
                                                    <td className="px-4 py-2">{line.description}</td>
                                                    <td className="px-4 py-2 text-right">{line.debit > 0 ? formatCurrency(line.debit) : ''}</td>
                                                    <td className="px-4 py-2 text-right">{line.credit > 0 ? formatCurrency(line.credit) : ''}</td>
                                                    <td className={`px-4 py-2 text-right font-medium ${getBalanceClass(line.balance)}`}>{formatCurrency(line.balance)}</td>
                                                </tr>
                                            ))}
                                            <tr className="bg-gray-100 font-bold">
                                                <td colSpan="5" className="px-4 py-2">Closing Balance</td>
                                                <td className={`px-4 py-2 text-right font-bold ${getBalanceClass(reportData.closing_balance, 'text-blue-600')}`}>
                                                    {formatCurrency(reportData.closing_balance)}
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            )}

                            {/* Tax Report */}
                            {reportData && activeReport === 'tax-report' && (
                                <div className="bg-white p-6 rounded-lg text-gray-900 shadow-sm border border-gray-200">
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900">
                                        Tax Report - Form 10 (نموذج 10)
                                        <div className="text-sm font-normal text-gray-500">
                                            {formatDate(reportData.from_date)} to {formatDate(reportData.to_date)}
                                        </div>
                                    </h2>

                                    <div className="grid grid-cols-2 gap-8">
                                        <div className="bg-green-50 p-4 rounded-lg border border-green-100">
                                            <h3 className="font-bold text-green-800 mb-4">
                                                Output Tax (ضريبة مخرجات) - Sales
                                            </h3>
                                            {reportData.sales_lines.length === 0 ? (
                                                <p className="text-gray-500">No sales transactions</p>
                                            ) : (
                                                reportData.sales_lines.map((line, idx) => (
                                                    <div key={idx} className="flex justify-between py-1 text-gray-800">
                                                        <span>{line.tax_name}</span>
                                                        <span>{formatCurrency(line.tax_amount)}</span>
                                                    </div>
                                                ))
                                            )}
                                            <div className="flex justify-between py-2 border-t mt-2 font-bold text-gray-900">
                                                <span>Total Sales Base</span>
                                                <span>{formatCurrency(reportData.total_sales_base)}</span>
                                            </div>
                                            <div className="flex justify-between py-1 font-bold text-green-700">
                                                <span>VAT Collected</span>
                                                <span>{formatCurrency(reportData.total_sales_tax)}</span>
                                            </div>
                                        </div>

                                        <div className="bg-blue-50 p-4 rounded-lg border border-blue-100">
                                            <h3 className="font-bold text-blue-800 mb-4">
                                                Input Tax (ضريبة مدخلات) - Purchases
                                            </h3>
                                            {reportData.purchase_lines.length === 0 ? (
                                                <p className="text-gray-500">No purchase transactions</p>
                                            ) : (
                                                reportData.purchase_lines.map((line, idx) => (
                                                    <div key={idx} className="flex justify-between py-1 text-gray-800">
                                                        <span>{line.tax_name}</span>
                                                        <span>{formatCurrency(line.tax_amount)}</span>
                                                    </div>
                                                ))
                                            )}
                                            <div className="flex justify-between py-2 border-t mt-2 font-bold text-gray-900">
                                                <span>Total Purchase Base</span>
                                                <span>{formatCurrency(reportData.total_purchase_base)}</span>
                                            </div>
                                            <div className="flex justify-between py-1 font-bold text-blue-700">
                                                <span>VAT Paid</span>
                                                <span>{formatCurrency(reportData.total_purchase_tax)}</span>
                                            </div>
                                        </div>
                                    </div>

                                    <div className="mt-6 p-4 bg-gray-100 rounded-lg">
                                        <div className="flex justify-between items-center text-xl">
                                            <span className="font-bold text-gray-900">
                                                Net VAT Payable (صافي الضريبة المستحقة)
                                            </span>
                                            <span className={`font-bold text-2xl ${getNetTaxClass()}`}>
                                                {formatCurrency(reportData.net_tax_payable)}
                                            </span>
                                        </div>
                                        <p className="text-sm text-gray-500 mt-2">
                                            {reportData.net_tax_payable >= 0
                                                ? 'Amount to be paid to Tax Authority'
                                                : 'Credit balance (refund eligible)'}
                                        </p>
                                    </div>
                                </div>
                            )}

                            {/* Trial Balance */}
                            {reportData && activeReport === 'trial-balance' && (
                                <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200 text-gray-900">
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900">
                                        Trial Balance (ميزان المراجعة)
                                        <div className="text-sm font-normal text-gray-500">
                                            {formatDate(reportData.from_date)} to {formatDate(reportData.to_date)}
                                        </div>
                                    </h2>

                                    {!reportData.is_balanced && (
                                        <div className="p-4 bg-red-100 border-l-4 border-red-500 text-red-700 mb-6">
                                            <p className="font-bold text-lg">⚠️ UNBALANCED!</p>
                                            <p>Total Debits and Credits do not match. Please investigate journal entries.</p>
                                        </div>
                                    )}

                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm">
                                            <thead className="bg-gray-50 border-b">
                                                <tr>
                                                    <th className="px-4 py-2 text-left">Code</th>
                                                    <th className="px-4 py-2 text-left">Account</th>
                                                    <th className="px-4 py-2 text-right">Initial Balance</th>
                                                    <th className="px-4 py-2 text-right text-green-700">Debit</th>
                                                    <th className="px-4 py-2 text-right text-red-700">Credit</th>
                                                    <th className="px-4 py-2 text-right font-bold">Ending Balance</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {reportData.lines.map((line, idx) => (
                                                    <tr key={idx} className="border-b hover:bg-gray-50 transition-colors">
                                                        <td className="px-4 py-2">{line.account_code}</td>
                                                        <td className="px-4 py-2">{line.account_name}</td>
                                                        <td className="px-4 py-2 text-right">{formatCurrency(line.initial_balance)}</td>
                                                        <td className="px-4 py-2 text-right text-green-700">{formatCurrency(line.debit)}</td>
                                                        <td className="px-4 py-2 text-right text-red-700">{formatCurrency(line.credit)}</td>
                                                        <td className={`px-4 py-2 text-right font-medium ${getBalanceClass(line.ending_balance)}`}>{formatCurrency(line.ending_balance)}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                            <tfoot className="bg-gray-100 font-bold sticky bottom-0">
                                                <tr>
                                                    <td colSpan="2" className="px-4 py-2 text-right">TOTALS</td>
                                                    <td className="px-4 py-2 text-right">{formatCurrency(reportData.total_initial)}</td>
                                                    <td className="px-4 py-2 text-right text-green-700">{formatCurrency(reportData.total_debit)}</td>
                                                    <td className="px-4 py-2 text-right text-red-700">{formatCurrency(reportData.total_credit)}</td>
                                                    <td className={`px-4 py-2 text-right font-bold ${getBalanceClass(reportData.total_ending)}`}>{formatCurrency(reportData.total_ending)}</td>
                                                </tr>
                                            </tfoot>
                                        </table>
                                    </div>
                                </div>
                            )}

                            {/* General Ledger */}
                            {reportData && activeReport === 'general-ledger' && (
                                <div>
                                    <h2 className="text-xl font-bold text-center mb-6 text-gray-900 dark:text-white">
                                        General Ledger (الأستاذ العام)
                                        <div className="text-sm font-normal text-gray-500">
                                            {reportData.account_code} - {reportData.account_name}
                                        </div>
                                        <div className="text-sm font-normal text-gray-500">
                                            {formatDate(reportData.from_date)} to {formatDate(reportData.to_date)}
                                        </div>
                                    </h2>

                                    <div className="overflow-x-auto">
                                        <table className="w-full text-sm bg-white dark:bg-gray-100">
                                            <thead className="bg-gray-100 dark:bg-gray-200">
                                                <tr>
                                                    <th className="px-4 py-2 text-left text-gray-800">Date</th>
                                                    <th className="px-4 py-2 text-left text-gray-800">J.E. Ref</th>
                                                    <th className="px-4 py-2 text-left text-gray-800">Partner</th>
                                                    <th className="px-4 py-2 text-left text-gray-800">Label (البيان)</th>
                                                    <th className="px-4 py-2 text-right text-green-700">Debit (مدين)</th>
                                                    <th className="px-4 py-2 text-right text-red-700">Credit (دائن)</th>
                                                    <th className="px-4 py-2 text-right font-bold text-gray-800">Balance (رصيد)</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {/* Opening Balance Row */}
                                                <tr className="bg-blue-50 font-medium">
                                                    <td colSpan="6" className="px-4 py-2 text-gray-800">Opening Balance (رصيد افتتاحي)</td>
                                                    <td className={`px-4 py-2 text-right font-bold ${getBalanceClass(reportData.opening_balance, 'text-blue-600')}`}>
                                                        {formatCurrency(reportData.opening_balance)}
                                                    </td>
                                                </tr>

                                                {/* Transaction Lines */}
                                                {reportData.lines.map((line, idx) => (
                                                    <tr key={idx} className="border-b border-gray-200 hover:bg-gray-50 bg-white">
                                                        <td className="px-4 py-2 text-gray-800">{formatDate(line.date)}</td>
                                                        <td className="px-4 py-2 text-blue-600">{line.je_ref || '-'}</td>
                                                        <td className="px-4 py-2 text-gray-800">{line.partner_name || '-'}</td>
                                                        <td className="px-4 py-2 text-gray-800">{line.label}</td>
                                                        <td className="px-4 py-2 text-right text-gray-800">{line.debit > 0 ? formatCurrency(line.debit) : ''}</td>
                                                        <td className="px-4 py-2 text-right text-gray-800">{line.credit > 0 ? formatCurrency(line.credit) : ''}</td>
                                                        <td className={`px-4 py-2 text-right font-medium ${getBalanceClass(line.cumulative_balance)}`}>{formatCurrency(line.cumulative_balance)}</td>
                                                    </tr>
                                                ))}

                                                {/* Closing Balance Row */}
                                                <tr className="bg-green-50 font-bold">
                                                    <td colSpan="6" className="px-4 py-2 text-gray-800">Closing Balance (رصيد ختامي)</td>
                                                    <td className={`px-4 py-2 text-right font-bold ${getBalanceClass(reportData.closing_balance, 'text-green-600')}`}>
                                                        {formatCurrency(reportData.closing_balance)}
                                                    </td>
                                                </tr>
                                            </tbody>
                                        </table>
                                    </div>

                                    {reportData.lines.length === 0 && (
                                        <div className="text-center py-8 text-gray-500">
                                            No transactions found in this period.
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default FinancialReports;
