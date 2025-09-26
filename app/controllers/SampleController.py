from app.utils.Http import response_success, response_error
from app import schemas

class SampleController:
    def process_input(self, payload: schemas.SimulateItem):
        return response_success({"message": "Input processed", "version": 1,"input": payload.model_dump()})

sampleController = SampleController()
