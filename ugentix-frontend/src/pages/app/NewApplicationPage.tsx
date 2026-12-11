import { useNavigate } from 'react-router-dom';
import { Card } from '../../components/ui';
import { ApplicationForm } from '../../components/applications/ApplicationForm';
import { BackLink } from '../../components/applications/DetailLists';
import { applicationService } from '../../services/applications';
import '../../components/applications/applications.css';

export function NewApplicationPage() {
  const navigate = useNavigate();
  return (
    <div className="page" style={{ maxWidth: 640 }}>
      <BackLink to="/applications">Back to applications</BackLink>
      <div className="page-head"><div><h1>Add Application</h1><p>Tell UGENTIX which web application you want to test.</p></div></div>
      <Card padding="lg">
        <ApplicationForm
          submitLabel="Save application"
          onCancel={() => navigate('/applications')}
          onSubmit={async (draft) => {
            const created = await applicationService.createApplication(draft);
            navigate(`/applications/${created.application_id}`, { state: { notice: 'Application saved .' } });
          }}
        />
      </Card>
    </div>
  );
}
