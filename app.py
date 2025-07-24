import streamlit as st
import pandas as pd
from accessibility_agent import AccessibilityAgent
from database import DatabaseManager
from datetime import datetime
import time

# Page configuration
st.set_page_config(
    page_title="Web Accessibility Checker",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
.metric-card {
    background-color: #f0f2f6;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #4CAF50;
}
.issue-card {
    background-color: #ffebee;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #f44336;
    margin-bottom: 0.5rem;
    color: #000000;
    font-weight: 500;
}
.warning-card {
    background-color: #fff3e0;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #ff9800;
    margin-bottom: 0.5rem;
    color: #000000;
    font-weight: 500;
}
.success-card {
    background-color: #e8f5e8;
    padding: 1rem;
    border-radius: 0.5rem;
    border-left: 4px solid #4caf50;
    margin-bottom: 0.5rem;
    color: #000000;
    font-weight: 500;
}
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def init_database():
    """Initialize database connection"""
    return DatabaseManager()

def main():
    st.title("🔍 Web Accessibility Checker")
    st.markdown("**Analyze websites for WCAG compliance and accessibility issues**")
    
    # Initialize database
    db = init_database()
    
    # Sidebar
    with st.sidebar:
        st.header("About")
        st.markdown("""
        This tool analyzes websites for accessibility issues including:
        - Alt text for images
        - Form labels
        - Heading structure
        - Link accessibility
        - Page title and language
        - Table accessibility
        - Skip navigation links
        """)
        
        st.header("WCAG Guidelines")
        st.markdown("""
        This checker follows **Web Content Accessibility Guidelines (WCAG) 2.1** principles:
        - **Perceivable**: Information must be presentable in ways users can perceive
        - **Operable**: Interface components must be operable
        - **Understandable**: Information and UI operation must be understandable
        - **Robust**: Content must be robust enough for interpretation by assistive technologies
        """)
    
    # Main content
    st.header("Enter Website URL")
    
    # URL input with validation
    col1, col2 = st.columns([4, 1])
    
    with col1:
        url_input = st.text_input(
            "Website URL", 
            placeholder="https://example.com",
            help="Enter the full URL including https:// or http://"
        )
    
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)  # Add spacing
        analyze_button = st.button("🔍 Analyze", type="primary", use_container_width=True)
    
    # URL validation and processing
    if analyze_button and url_input:
        # Add protocol if missing
        if not url_input.startswith(('http://', 'https://')):
            url_input = 'https://' + url_input
        
        # Validate URL format
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url_input)
            if not all([parsed.scheme, parsed.netloc]):
                st.error("Please enter a valid URL")
                return
        except:
            st.error("Please enter a valid URL")
            return
        
        # Run accessibility check
        with st.spinner(f"Analyzing {url_input}..."):
            try:
                agent = AccessibilityAgent(url_input)
                agent.run_checks()
                
                # Get results
                results = agent.get_summary()
                assessment = agent.get_assessment()
                
                # Save to database
                try:
                    analysis_id = db.save_analysis(url_input, results, assessment)
                except Exception as e:
                    st.warning("Analysis completed but couldn't save to database. Results will still be displayed.")
                    analysis_id = None
                
                # Store results in session state
                st.session_state.last_analysis = {
                    'id': analysis_id,
                    'url': url_input,
                    'timestamp': datetime.now(),
                    'results': results,
                    'assessment': assessment
                }
                
                st.success("Analysis completed and saved to database!")
                
            except Exception as e:
                st.error(f"Error analyzing website: {str(e)}")
                return
    
    elif analyze_button and not url_input:
        st.error("Please enter a URL to analyze")
    
    # Display results if available
    if 'last_analysis' in st.session_state:
        display_results(st.session_state.last_analysis, db)
    
    # Show database statistics and history
    show_database_features(db)

def display_results(analysis_data, db):
    """Display the accessibility analysis results"""
    url = analysis_data['url']
    timestamp = analysis_data['timestamp']
    results = analysis_data['results']
    assessment_level, assessment_text, assessment_type = analysis_data['assessment']
    
    st.header("📊 Accessibility Report")
    
    # Report header
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown(f"**URL:** {url}")
        st.markdown(f"**Analyzed:** {timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    
    with col2:
        if st.button("📄 Export Report", help="Download detailed report"):
            export_report(analysis_data)
    
    with col3:
        # Show URL history if available
        try:
            url_history = db.get_url_history(url)
            if len(url_history) > 1:
                st.markdown(f"**History:** {len(url_history)} analyses")
        except Exception:
            # Silently skip history if database has issues
            pass
    
    # Overall assessment
    st.subheader("Overall Assessment")
    
    if assessment_type == "success":
        st.success(f"**{assessment_level}** - {assessment_text}")
    elif assessment_type == "warning":
        st.warning(f"**{assessment_level}** - {assessment_text}")
    else:
        st.error(f"**{assessment_level}** - {assessment_text}")
    
    # Summary metrics
    st.subheader("📈 Summary")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            label="🔴 Critical Issues",
            value=results['total_issues']
        )
    
    with col2:
        st.metric(
            label="🟡 Warnings",
            value=results['total_warnings']
        )
    
    with col3:
        st.metric(
            label="🟢 Passed Checks",
            value=results['total_passed']
        )
    
    # Detailed results in tabs
    tab1, tab2, tab3 = st.tabs(["🔴 Critical Issues", "🟡 Warnings", "🟢 Passed Checks"])
    
    with tab1:
        if results['issues']:
            st.markdown(f"**Found {results['total_issues']} critical accessibility issues:**")
            for i, issue in enumerate(results['issues'], 1):
                if isinstance(issue, dict):
                    st.markdown(f"""
                    <div class="issue-card">
                        <div style="margin-bottom: 8px;">
                            <strong>{i}. {issue['message']}</strong>
                        </div>
                        <div style="font-size: 0.9em; margin-bottom: 4px;">
                            <strong>Location:</strong> {issue['location']}
                        </div>
                        <div style="font-size: 0.9em; margin-bottom: 4px;">
                            <strong>Element:</strong> <code style="background-color: #f5f5f5; padding: 2px 4px; border-radius: 3px;">{issue['element'].replace('<', '&lt;').replace('>', '&gt;')}</code>
                        </div>
                        <div style="font-size: 0.9em; background-color: #e8f4fd; padding: 8px; border-radius: 4px; border-left: 3px solid #1976d2;">
                            <strong>🔧 How to fix:</strong> {issue['fix']}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    # Backward compatibility for old string format
                    st.markdown(f"""
                    <div class="issue-card">
                        <strong>{i}.</strong> {issue}
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.success("🎉 No critical issues found!")
    
    with tab2:
        if results['warnings']:
            st.markdown(f"**Found {results['total_warnings']} potential improvements:**")
            for i, warning in enumerate(results['warnings'], 1):
                if isinstance(warning, dict):
                    st.markdown(f"""
                    <div class="warning-card">
                        <div style="margin-bottom: 8px;">
                            <strong>{i}. {warning['message']}</strong>
                        </div>
                        <div style="font-size: 0.9em; margin-bottom: 4px;">
                            <strong>Location:</strong> {warning['location']}
                        </div>
                        <div style="font-size: 0.9em; margin-bottom: 4px;">
                            <strong>Element:</strong> <code style="background-color: #f5f5f5; padding: 2px 4px; border-radius: 3px;">{warning['element'].replace('<', '&lt;').replace('>', '&gt;')}</code>
                        </div>
                        <div style="font-size: 0.9em; background-color: #fff8e1; padding: 8px; border-radius: 4px; border-left: 3px solid #ff9800;">
                            <strong>💡 Suggestion:</strong> {warning['fix']}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    # Backward compatibility for old string format
                    st.markdown(f"""
                    <div class="warning-card">
                        <strong>{i}.</strong> {warning}
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.success("🎉 No warnings found!")
    
    with tab3:
        if results['passed_checks']:
            st.markdown(f"**{results['total_passed']} accessibility checks passed:**")
            for i, check in enumerate(results['passed_checks'], 1):
                st.markdown(f"""
                <div class="success-card">
                    <strong>{i}.</strong> {check}
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No checks passed - this may indicate significant accessibility issues.")

def export_report(analysis_data):
    """Export the accessibility report as a downloadable file"""
    url = analysis_data['url']
    timestamp = analysis_data['timestamp']
    results = analysis_data['results']
    assessment_level, assessment_text, _ = analysis_data['assessment']
    
    # Create report content
    report_content = f"""ACCESSIBILITY REPORT
{'=' * 60}
URL: {url}
Analyzed: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}
{'=' * 60}

SUMMARY:
🔴 Critical Issues: {results['total_issues']}
🟡 Warnings: {results['total_warnings']}
🟢 Passed Checks: {results['total_passed']}

OVERALL ASSESSMENT: {assessment_level}
{assessment_text}

"""
    
    # Add critical issues
    if results['issues']:
        report_content += f"\n🔴 CRITICAL ISSUES ({results['total_issues']}):\n"
        for i, issue in enumerate(results['issues'], 1):
            if isinstance(issue, dict):
                report_content += f"  {i}. {issue['message']}\n"
                report_content += f"     Location: {issue['location']}\n"
                report_content += f"     Element: {issue['element']}\n"
                report_content += f"     Fix: {issue['fix']}\n\n"
            else:
                report_content += f"  {i}. {issue}\n"
    
    # Add warnings
    if results['warnings']:
        report_content += f"\n🟡 WARNINGS ({results['total_warnings']}):\n"
        for i, warning in enumerate(results['warnings'], 1):
            if isinstance(warning, dict):
                report_content += f"  {i}. {warning['message']}\n"
                report_content += f"     Location: {warning['location']}\n"
                report_content += f"     Element: {warning['element']}\n"
                report_content += f"     Suggestion: {warning['fix']}\n\n"
            else:
                report_content += f"  {i}. {warning}\n"
    
    # Add passed checks
    if results['passed_checks']:
        report_content += f"\n🟢 PASSED CHECKS ({results['total_passed']}):\n"
        for i, check in enumerate(results['passed_checks'], 1):
            report_content += f"  {i}. {check}\n"
    
    report_content += f"\n{'=' * 60}\nGenerated by Web Accessibility Checker\n"
    
    # Create download button
    filename = f"accessibility_report_{timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
    st.download_button(
        label="📄 Download Report",
        data=report_content,
        file_name=filename,
        mime="text/plain",
        help="Download detailed accessibility report as text file"
    )

def show_database_features(db):
    """Show database statistics and recent analyses"""
    st.header("📊 Analysis Statistics")
    
    try:
        # Get summary stats
        stats = db.get_summary_stats()
    except Exception as e:
        st.error(f"Database connection issue. Please refresh the page.")
        st.info("The app will continue to work for new analyses, but history features may be temporarily unavailable.")
        return
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Analyses", stats['total_analyses'])
    with col2:
        st.metric("Avg Issues", stats['avg_issues'])
    with col3:
        st.metric("Avg Warnings", stats['avg_warnings'])
    with col4:
        st.metric("Avg Passed", stats['avg_passed'])
    
    # Recent analyses
    if stats['total_analyses'] > 0:
        st.subheader("📚 Recent Analyses")
        recent_analyses = db.get_recent_analyses(10)
        
        # Create a dataframe for display
        if recent_analyses:
            df_data = []
            for analysis in recent_analyses:
                df_data.append({
                    'URL': analysis['url'][:50] + '...' if len(analysis['url']) > 50 else analysis['url'],
                    'Analyzed': analysis['analyzed_at'].strftime('%Y-%m-%d %H:%M'),
                    'Issues': analysis['total_issues'],
                    'Warnings': analysis['total_warnings'],
                    'Passed': analysis['total_passed'],
                    'Assessment': analysis['assessment_level']
                })
            
            df = pd.DataFrame(df_data)
            
            # Display with click handler
            selected_row = st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row"
            )
            
            # Handle row selection
            if selected_row.selection.rows:
                selected_index = selected_row.selection.rows[0]
                selected_analysis = recent_analyses[selected_index]
                
                # Convert to session format
                st.session_state.last_analysis = {
                    'id': selected_analysis['id'],
                    'url': selected_analysis['url'],
                    'timestamp': selected_analysis['analyzed_at'],
                    'results': {
                        'total_issues': selected_analysis['total_issues'],
                        'total_warnings': selected_analysis['total_warnings'],
                        'total_passed': selected_analysis['total_passed'],
                        'issues': selected_analysis['issues'],
                        'warnings': selected_analysis['warnings'],
                        'passed_checks': selected_analysis['passed_checks']
                    },
                    'assessment': (selected_analysis['assessment_level'], selected_analysis['assessment_text'], 'info')
                }
                st.rerun()

if __name__ == "__main__":
    main()
