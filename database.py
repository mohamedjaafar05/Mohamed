import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import json

Base = declarative_base()

class AccessibilityAnalysis(Base):
    __tablename__ = 'accessibility_analyses'
    
    id = Column(Integer, primary_key=True)
    url = Column(String(500), nullable=False)
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    total_issues = Column(Integer, default=0)
    total_warnings = Column(Integer, default=0)
    total_passed = Column(Integer, default=0)
    assessment_level = Column(String(20))
    assessment_text = Column(Text)
    issues = Column(Text)  # JSON string
    warnings = Column(Text)  # JSON string
    passed_checks = Column(Text)  # JSON string

class DatabaseManager:
    def __init__(self):
        # Use PostgreSQL if available, otherwise SQLite
        database_url = os.getenv('DATABASE_URL')
        if database_url:
            self.engine = create_engine(database_url, pool_pre_ping=True)
        else:
            # Fallback to SQLite for local development
            self.engine = create_engine('sqlite:///accessibility_reports.db')
        
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
    
    def get_session(self):
        """Get a new database session"""
        return self.Session()
    
    def save_analysis(self, url, results, assessment):
        """Save an accessibility analysis to the database"""
        session = self.get_session()
        try:
            assessment_level, assessment_text, _ = assessment
            
            analysis = AccessibilityAnalysis(
                url=url,
                analyzed_at=datetime.utcnow(),
                total_issues=results['total_issues'],
                total_warnings=results['total_warnings'],
                total_passed=results['total_passed'],
                assessment_level=assessment_level,
                assessment_text=assessment_text,
                issues=json.dumps(results['issues']),
                warnings=json.dumps(results['warnings']),
                passed_checks=json.dumps(results['passed_checks'])
            )
            
            session.add(analysis)
            session.commit()
            analysis_id = analysis.id
            return analysis_id
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_recent_analyses(self, limit=10):
        """Get recent accessibility analyses"""
        session = self.get_session()
        try:
            analyses = session.query(AccessibilityAnalysis)\
                .order_by(AccessibilityAnalysis.analyzed_at.desc())\
                .limit(limit)\
                .all()
            
            results = []
            for analysis in analyses:
                results.append({
                    'id': analysis.id,
                    'url': analysis.url,
                    'analyzed_at': analysis.analyzed_at,
                    'total_issues': analysis.total_issues,
                    'total_warnings': analysis.total_warnings,
                    'total_passed': analysis.total_passed,
                    'assessment_level': analysis.assessment_level,
                    'assessment_text': analysis.assessment_text,
                    'issues': json.loads(analysis.issues) if analysis.issues else [],
                    'warnings': json.loads(analysis.warnings) if analysis.warnings else [],
                    'passed_checks': json.loads(analysis.passed_checks) if analysis.passed_checks else []
                })
            
            return results
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_analysis_by_id(self, analysis_id):
        """Get a specific analysis by ID"""
        session = self.get_session()
        try:
            analysis = session.query(AccessibilityAnalysis)\
                .filter(AccessibilityAnalysis.id == analysis_id)\
                .first()
            
            if not analysis:
                return None
            
            return {
                'id': analysis.id,
                'url': analysis.url,
                'analyzed_at': analysis.analyzed_at,
                'total_issues': analysis.total_issues,
                'total_warnings': analysis.total_warnings,
                'total_passed': analysis.total_passed,
                'assessment_level': analysis.assessment_level,
                'assessment_text': analysis.assessment_text,
                'issues': json.loads(analysis.issues) if analysis.issues else [],
                'warnings': json.loads(analysis.warnings) if analysis.warnings else [],
                'passed_checks': json.loads(analysis.passed_checks) if analysis.passed_checks else []
            }
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_url_history(self, url):
        """Get analysis history for a specific URL"""
        session = self.get_session()
        try:
            analyses = session.query(AccessibilityAnalysis)\
                .filter(AccessibilityAnalysis.url == url)\
                .order_by(AccessibilityAnalysis.analyzed_at.desc())\
                .limit(5)\
                .all()
            
            results = []
            for analysis in analyses:
                results.append({
                    'id': analysis.id,
                    'analyzed_at': analysis.analyzed_at,
                    'total_issues': analysis.total_issues,
                    'total_warnings': analysis.total_warnings,
                    'total_passed': analysis.total_passed,
                    'assessment_level': analysis.assessment_level
                })
            
            return results
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_summary_stats(self):
        """Get summary statistics"""
        session = self.get_session()
        try:
            total_analyses = session.query(AccessibilityAnalysis).count()
            
            if total_analyses == 0:
                return {
                    'total_analyses': 0,
                    'avg_issues': 0,
                    'avg_warnings': 0,
                    'avg_passed': 0,
                    'most_common_issues': []
                }
            
            # Get averages
            avg_stats = session.query(
                func.avg(AccessibilityAnalysis.total_issues).label('avg_issues'),
                func.avg(AccessibilityAnalysis.total_warnings).label('avg_warnings'),
                func.avg(AccessibilityAnalysis.total_passed).label('avg_passed')
            ).first()
            
            return {
                'total_analyses': total_analyses,
                'avg_issues': round(float(avg_stats.avg_issues), 1) if avg_stats and avg_stats.avg_issues else 0,
                'avg_warnings': round(float(avg_stats.avg_warnings), 1) if avg_stats and avg_stats.avg_warnings else 0,
                'avg_passed': round(float(avg_stats.avg_passed), 1) if avg_stats and avg_stats.avg_passed else 0
            }
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def delete_analysis(self, analysis_id):
        """Delete an analysis by ID"""
        session = self.get_session()
        try:
            analysis = session.query(AccessibilityAnalysis)\
                .filter(AccessibilityAnalysis.id == analysis_id)\
                .first()
            
            if analysis:
                session.delete(analysis)
                session.commit()
                return True
            return False
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()